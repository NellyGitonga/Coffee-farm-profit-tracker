"""Check the database connection and show which tables exist.

Run from the project folder:   python -m scripts.check_db
"""

from sqlalchemy import inspect, text

from core.db import APP_SCHEMA, DatabaseNotConfigured, check_connection, get_engine


def main() -> int:
    try:
        ok, message = check_connection()
    except DatabaseNotConfigured as exc:
        print(f"NOT CONFIGURED: {exc}")
        return 1

    if not ok:
        print(f"CONNECTION FAILED: {message}")
        return 1

    print(f"Connected: {message}")
    engine = get_engine()
    tables = sorted(inspect(engine).get_table_names(schema=APP_SCHEMA if engine.dialect.name == "postgresql" else None))
    print(f"Tables: {', '.join(tables) if tables else '(none - run: alembic upgrade head)'}")

    if "expense_categories" in tables:
        with engine.connect() as conn:
            names = conn.execute(text("SELECT name FROM expense_categories ORDER BY name")).scalars().all()
        print(f"Expense categories: {', '.join(names)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
