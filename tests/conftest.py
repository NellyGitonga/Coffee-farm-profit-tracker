import os

import pytest
from alembic import command
from alembic.config import Config


@pytest.fixture()
def db(tmp_path, monkeypatch):
    """A fresh SQLite database with the real migrations applied."""
    url = f"sqlite:///{(tmp_path / 'test.sqlite').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.delenv("COFFEE_OFFLINE", raising=False)
    from core import db as dbmod

    dbmod.get_engine.cache_clear()
    dbmod._session_factory.cache_clear()
    command.upgrade(Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini")), "head")
    yield url
    dbmod.get_engine().dispose()
    dbmod.get_engine.cache_clear()
    dbmod._session_factory.cache_clear()
