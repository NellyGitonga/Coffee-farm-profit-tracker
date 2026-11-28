import streamlit as st
from sqlalchemy.exc import OperationalError

from core.sync import sync_now

st.title("🔄 Sync with online")
st.write("This laptop is in **offline mode**: everything you enter is saved here first. "
         "When you have internet, press the button to send your changes online and fetch "
         "anything entered on the phone.")

if st.button("Sync now", type="primary"):
    with st.spinner("Syncing…"):
        try:
            report = sync_now()
        except OperationalError:
            st.error("Can't reach the online database. Check the internet connection and try again.")
            st.stop()
    st.session_state["last_sync"] = report

report = st.session_state.get("last_sync")
if report:
    (st.warning if report.conflicts else st.success)(report.summary())
    for c in report.conflicts:
        st.write(f"- {c}")
    if report.conflicts:
        st.caption("These records clash with something entered on the other device (for example, two payments "
                   "for the same season). Open the record on each device, keep the right one, delete the other, "
                   "then sync again.")
