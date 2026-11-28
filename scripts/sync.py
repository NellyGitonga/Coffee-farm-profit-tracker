"""Sync the laptop's offline copy with Aiven.   python -m scripts.sync"""

from sqlalchemy.exc import OperationalError

from core.sync import sync_now


def main() -> int:
    try:
        report = sync_now()
    except OperationalError:
        print("Offline: couldn't reach the online database. Your changes stay on this laptop.")
        return 0
    print(report.summary())
    for c in report.conflicts:
        print(" -", c)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
