"""Coffee Profit Tracker - Streamlit entry point.

Run:  streamlit run app.py
"""

import streamlit as st

from core.auth import login_gate
from core.db import DatabaseNotConfigured, check_connection, is_offline_mode

st.set_page_config(page_title="Coffee Profit Tracker", page_icon="☕", layout="wide")

if not login_gate():
    st.stop()

ok, message = (False, "")
try:
    ok, message = check_connection()
except DatabaseNotConfigured as exc:
    message = str(exc)

if not ok:
    st.title("☕ Coffee Profit Tracker")
    st.error("Cannot reach the database.")
    if not is_offline_mode():
        st.markdown("If you have no internet connection, use the laptop's **offline mode** "
                    "(double-click `run_offline.bat`).")
    with st.expander("Details"):
        st.code(message)
    st.stop()

pages = {
    "": [st.Page("views/dashboard.py", title="Dashboard", icon="☕", default=True)],
    "Records": [
        st.Page("views/deliveries.py", title="Deliveries", icon="🚚"),
        st.Page("views/expenses.py", title="Expenses", icon="💸"),
        st.Page("views/payment.py", title="Payment", icon="💰"),
        st.Page("views/seasons.py", title="Seasons", icon="📅"),
    ],
    "Analysis": [
        st.Page("views/report.py", title="Season Report", icon="📄"),
        st.Page("views/compare.py", title="Compare Seasons", icon="📊"),
        st.Page("views/beanhelp.py", title="Beanhelp", icon="🌱"),
    ],
}
if is_offline_mode():
    pages["Offline"] = [st.Page("views/sync.py", title="Sync with online", icon="🔄")]

nav = st.navigation(pages)

with st.sidebar:
    if is_offline_mode():
        st.warning("**Offline mode.** Changes are saved on this laptop. Sync when you're online.")
    if st.session_state.get("logged_in") and st.button("Log out"):
        st.session_state.clear()
        st.rerun()

nav.run()
