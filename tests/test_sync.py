from datetime import date

from alembic import command
from alembic.config import Config
from sqlalchemy import select

from core.db import make_engine
from core.models import Base
from core.sync import sync


def _db(tmp_path, name, monkeypatch):
    url = f"sqlite:///{(tmp_path / name).as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    from core import db as dbmod
    dbmod.get_engine.cache_clear()
    command.upgrade(Config("alembic.ini"), "head")
    dbmod.get_engine().dispose()
    dbmod.get_engine.cache_clear()
    return make_engine(url)


def _use(engine, monkeypatch):
    from core import db as dbmod
    monkeypatch.setattr(dbmod, "get_engine", lambda: engine)
    dbmod._session_factory.cache_clear()


def _count(engine, table):
    with engine.connect() as c:
        return len(c.execute(select(Base.metadata.tables[table])).all())


def test_two_way_sync_and_deletions(tmp_path, monkeypatch):
    from core import services as sv

    laptop, cloud = _db(tmp_path, "laptop.sqlite", monkeypatch), _db(tmp_path, "cloud.sqlite", monkeypatch)

    _use(cloud, monkeypatch)
    s = sv.create_season("2025/26", date.today(), date.today().replace(year=date.today().year + 1))
    sv.add_delivery(s.id, date.today(), 100)          # entered on the phone

    r = sync(laptop, cloud)
    assert r.downloaded == 2 and not r.conflicts             # season + delivery come down

    _use(laptop, monkeypatch)
    sv.add_delivery(s.id, date.today(), 250)          # entered offline
    sv.delete_delivery(next(d.id for d in sv.list_deliveries(s.id) if d.kg == 100))

    r = sync(laptop, cloud)
    assert r.uploaded == 1 and r.deleted == 1 and not r.conflicts
    assert _count(cloud, "deliveries") == 1 and _count(laptop, "deliveries") == 1

    # same season paid on both devices -> conflict reported, nothing broken
    sv.save_payment(s.id, date.today(), 50000)
    _use(cloud, monkeypatch)
    sv.save_payment(s.id, date.today(), 51000)
    r = sync(laptop, cloud)
    assert len(r.conflicts) == 2 and "payments" in r.conflicts[0]

    # a second sync with nothing new does nothing
    _use(laptop, monkeypatch)
    sv.delete_payment(s.id)
    sync(laptop, cloud)
    r = sync(laptop, cloud)
    assert (r.uploaded, r.downloaded, r.deleted, r.conflicts) == (0, 0, 0, [])
