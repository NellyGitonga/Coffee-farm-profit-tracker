"""Two-way sync between the laptop's offline copy (SQLite) and Aiven (PostgreSQL).

Rules, kept simple because there is one farmer:
  * Rows are matched by their UUID.
  * A row on only one side is copied to the other.
  * A row on both sides that differs: the one changed most recently (updated_at) wins.
  * A deletion (tombstone in `deletions`) on either side removes the row on both sides.
  * A row that breaks a rule on the other side (e.g. both sides recorded a payment
    for the same season) is skipped and reported as a conflict to fix by hand.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import delete, insert, select, update
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import IntegrityError

from core.models import Base

# Parents before children, so foreign keys are satisfied when inserting.
TABLE_ORDER = ["seasons", "expense_categories", "deliveries", "expenses", "payments"]


@dataclass
class SyncReport:
    uploaded: int = 0
    downloaded: int = 0
    deleted: int = 0
    conflicts: list[str] = field(default_factory=list)

    def summary(self) -> str:
        text = (f"Sent {self.uploaded} change(s) online, received {self.downloaded}, "
                f"applied {self.deleted} deletion(s).")
        if self.conflicts:
            text += f" {len(self.conflicts)} record(s) need checking."
        return text


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:  # SQLite stores UTC without a zone
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _for(conn: Connection, row: dict) -> dict:
    """Adapt datetimes for the target database."""
    out = dict(row)
    for k, v in out.items():
        if isinstance(v, datetime):
            v = _utc(v)
            out[k] = v.replace(tzinfo=None) if conn.dialect.name == "sqlite" else v
    return out


def _rows(conn: Connection, table) -> dict:
    return {r["id"]: dict(r) for r in conn.execute(select(table)).mappings()}


def _describe(table_name: str, row: dict) -> str:
    bits = [str(row[k]) for k in ("label", "name", "delivery_date", "expense_date", "payment_date",
                                  "kg", "amount_kes") if row.get(k) is not None]
    return f"{table_name}: {' · '.join(bits) or row['id']}"


def _try(conn: Connection, stmt, report: SyncReport, what: str) -> bool:
    savepoint = conn.begin_nested()
    try:
        conn.execute(stmt)
        savepoint.commit()
        return True
    except IntegrityError as exc:
        savepoint.rollback()
        report.conflicts.append(f"{what} ({str(exc.orig).splitlines()[0]})")
        return False


def sync(local: Engine, remote: Engine) -> SyncReport:
    report = SyncReport()
    tables = Base.metadata.tables
    tomb = tables["deletions"]

    with local.begin() as lc, remote.begin() as rc:
        # 1. share tombstones both ways
        l_tomb, r_tomb = _rows(lc, tomb), _rows(rc, tomb)
        for tid, row in l_tomb.items():
            if tid not in r_tomb:
                rc.execute(insert(tomb).values(**_for(rc, row)))
        for tid, row in r_tomb.items():
            if tid not in l_tomb:
                lc.execute(insert(tomb).values(**_for(lc, row)))
        dead = {row["row_id"] for row in {**l_tomb, **r_tomb}.values()}

        # 2. apply deletions, children first
        for name in reversed(TABLE_ORDER):
            t = tables[name]
            for conn in (lc, rc):
                ids = [i for i in conn.execute(select(t.c.id)).scalars() if i in dead]
                for i in ids:
                    if _try(conn, delete(t).where(t.c.id == i), report, f"deleting {name} {i}"):
                        report.deleted += 1

        # 3. copy new and changed rows, parents first
        for name in TABLE_ORDER:
            t = tables[name]
            lrows, rrows = _rows(lc, t), _rows(rc, t)
            for rid in lrows.keys() | rrows.keys():
                lrow, rrow = lrows.get(rid), rrows.get(rid)
                if rrow is None:
                    if _try(rc, insert(t).values(**_for(rc, lrow)), report, _describe(name, lrow)):
                        report.uploaded += 1
                elif lrow is None:
                    if _try(lc, insert(t).values(**_for(lc, rrow)), report, _describe(name, rrow)):
                        report.downloaded += 1
                else:
                    lt, rt = _utc(lrow["updated_at"]), _utc(rrow["updated_at"])
                    if lt > rt:
                        if _try(rc, update(t).where(t.c.id == rid).values(**_for(rc, lrow)), report, _describe(name, lrow)):
                            report.uploaded += 1
                    elif rt > lt:
                        if _try(lc, update(t).where(t.c.id == rid).values(**_for(lc, rrow)), report, _describe(name, rrow)):
                            report.downloaded += 1
    return report


def sync_now() -> SyncReport:
    """Sync the laptop copy with Aiven. Raises if Aiven can't be reached."""
    from core.db import get_local_url, get_remote_url, make_engine

    local = make_engine(get_local_url())
    remote = make_engine(get_remote_url(), connect_timeout=8)
    try:
        return sync(local, remote)
    finally:
        local.dispose()
        remote.dispose()
