"""Database connection.

Two modes:
  * Online (default, and on Streamlit Community Cloud): the Aiven PostgreSQL
    database. Its URL is looked up in this order:
      1. DATABASE_URL environment variable
      2. .streamlit/secrets.toml  ->  [database] url
      3. st.secrets["database"]["url"]
  * Offline (laptop only, COFFEE_OFFLINE=1): a local SQLite file,
    local_cache.sqlite, kept in step with Aiven by core/sync.py.
"""

import os
import tomllib
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# The Aiven database is shared with other projects, so all of this app's tables
# (and its Alembic version table) live in their own PostgreSQL schema.
APP_SCHEMA = "coffee"
SECRETS_FILE = PROJECT_ROOT / ".streamlit" / "secrets.toml"
LOCAL_DB_FILE = PROJECT_ROOT / "local_cache.sqlite"


class DatabaseNotConfigured(RuntimeError):
    pass


def is_offline_mode() -> bool:
    return os.environ.get("COFFEE_OFFLINE") == "1"


def read_secret(section: str, key: str):
    """Read a value from .streamlit/secrets.toml, falling back to st.secrets."""
    if SECRETS_FILE.exists():
        with SECRETS_FILE.open("rb") as f:
            value = tomllib.load(f).get(section, {}).get(key)
        if value:
            return value
    try:
        import streamlit as st

        return st.secrets[section][key]
    except Exception:
        return None


def _normalise_url(url: str) -> str:
    """Aiven gives 'postgres://...'; SQLAlchemy + psycopg 3 needs 'postgresql+psycopg://'."""
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def get_remote_url() -> str:
    """The Aiven (online) database URL."""
    url = os.environ.get("DATABASE_URL") or read_secret("database", "url")
    if not url:
        raise DatabaseNotConfigured(
            "No database URL found. Copy .streamlit/secrets.toml.example to "
            ".streamlit/secrets.toml and paste your Aiven Service URI."
        )
    return _normalise_url(url)


def get_local_url() -> str:
    return f"sqlite:///{LOCAL_DB_FILE.as_posix()}"


def get_database_url() -> str:
    """The database the app reads and writes right now."""
    return get_local_url() if is_offline_mode() else get_remote_url()


def make_engine(url: str, connect_timeout: int | None = None) -> Engine:
    connect_args = {}
    if url.startswith("postgresql"):
        # Unqualified table names resolve to the app's own schema only.
        connect_args["options"] = f"-csearch_path={APP_SCHEMA}"
        if connect_timeout:
            connect_args["connect_timeout"] = connect_timeout
        return create_engine(url, connect_args=connect_args,
                             pool_pre_ping=True,  # survive Aiven closing idle connections
                             pool_recycle=300)

    engine = create_engine(url)

    @event.listens_for(engine, "connect")
    def _sqlite_fk(dbapi_conn, _):  # SQLite ignores foreign keys unless asked
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

    return engine


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return make_engine(get_database_url())


@lru_cache(maxsize=1)
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


@contextmanager
def get_session():
    """Usage:  with get_session() as s: s.add(obj)  -- commits on success."""
    session = _session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_connection() -> tuple[bool, str]:
    """Return (ok, message). Never raises."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            version = ".".join(str(p) for p in (conn.dialect.server_version_info or ()))
        return True, f"{engine.dialect.name} {version}".strip()
    except Exception as exc:  # noqa: BLE001 - report any failure to the UI
        return False, f"{type(exc).__name__}: {exc}"
