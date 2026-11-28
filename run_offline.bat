@echo off
rem Coffee Profit Tracker - offline mode for this laptop.
rem Saves to local_cache.sqlite and syncs with Aiven whenever there is internet.
cd /d "%~dp0"
set COFFEE_OFFLINE=1
echo Preparing the offline copy...
.venv\Scripts\python.exe -m alembic upgrade head || goto :error
echo Syncing with the online database (skipped if there is no internet)...
.venv\Scripts\python.exe -m scripts.sync
.venv\Scripts\python.exe -m streamlit run app.py
goto :eof
:error
echo Something went wrong preparing the offline copy.
pause
