# Coffee Farm Profit Tracker

Record-keeping and profit analysis for one coffee farm that sells to one cooperative.
Tracks deliveries (kg), farm expenses and the single annual cooperative payment per
season, and works out the rate per kg, profit or loss, cost per kg and break-even rate.
**Beanhelp** explains the numbers in plain English (needs internet).

Stack: Streamlit · Python · PostgreSQL on Aiven · SQLAlchemy + Alembic · Claude API (Beanhelp)

## Pages

| Page | What it does |
|---|---|
| Dashboard | The current season at a glance: kg, spending, payment, profit/loss, biggest costs |
| Deliveries | Copy delivery receipts: date, kg, receipt no. Totals, CSV export, fix/delete |
| Expenses | Copy the expense book, by category. The season is picked from the date (can be changed) |
| Payment | The one annual payment per season. Shows the rate per kg |
| Seasons | Create the current season, plus at most **one** past season for comparison |
| Season Report | Full breakdown, downloadable as a printable file (print → Save as PDF) |
| Compare Seasons | Side-by-side table and charts across seasons |
| Beanhelp | Ask questions about your figures in plain language |
| Sync with online | Laptop offline mode only: send/receive changes |

## Setup (laptop)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .streamlit\secrets.toml.example .streamlit\secrets.toml   # then fill it in
.\.venv\Scripts\python.exe -m scripts.set_password              # app login password
.\.venv\Scripts\python.exe -m alembic upgrade head              # create/upgrade tables
.\.venv\Scripts\python.exe -m streamlit run app.py
```

`secrets.toml` holds the Aiven Service URI, the password hash and the Anthropic API key.
It is git-ignored. Never commit it.

### Offline mode (laptop)

Double-click **`run_offline.bat`**. The app then saves to `local_cache.sqlite` on the laptop,
so it works with no internet. Whenever there is a connection, it syncs at start-up, or press
**Sync with online** in the app. Records are matched by ID; the most recently changed copy wins,
deletions carry across, and clashes (e.g. a payment entered on both devices) are listed for you to fix.
The phone always uses the online app.

## Deploy (Streamlit Community Cloud)

1. Push this repo to GitHub.
2. On https://share.streamlit.io → **Create app** → pick this repo, branch `main`, file `app.py`.
3. **Advanced settings → Secrets**: paste the contents of your `.streamlit/secrets.toml`.
4. Deploy, then open the app URL on the phone and log in.

## Database

The Aiven database is shared with other projects, so this app keeps everything in its own
PostgreSQL schema, **`coffee`** (including Alembic's version table). It never touches other schemas.

Rules the database enforces:
- One payment per season (`payments.season_id` is unique).
- Seasons cannot overlap (PostgreSQL `EXCLUDE` constraint) and end after they start.
- kg and KES amounts must be greater than zero.
- Seasons with deliveries, expenses or a payment cannot be deleted.

## Project layout

| Path | Purpose |
|---|---|
| `app.py` | Entry point: login, navigation |
| `views/` | One file per page |
| `core/calculations.py` | All financial maths (pure Python, tested) |
| `core/services.py` | Reading/writing records, with validation |
| `core/models.py` | Database tables |
| `core/db.py` | Connection (online Aiven or offline SQLite) |
| `core/auth.py` | Password login |
| `core/ai.py` | Beanhelp (Claude API) |
| `core/sync.py` | Offline ↔ online sync |
| `migrations/` | Alembic schema migrations |
| `scripts/` | `check_db`, `set_password`, `sync` |
| `tests/` | `pytest` tests (calculations, services, sync, every page) |

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```
