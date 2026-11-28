from datetime import date, timedelta

import streamlit as st

from core import services
from core.ui import run_action, show_flash

st.title("📅 Seasons")
st.caption("Each season has a name and its own start and end dates. Seasons can't overlap.")
show_flash()

seasons = services.list_seasons()
today = date.today()


def _default_dates():
    """Suggest Oct–Sep, continuing from the latest season if there is one."""
    if seasons:
        latest = max(seasons, key=lambda s: s.end_date)
        start = latest.end_date + timedelta(days=1)
    else:
        start = date(today.year if today.month >= 10 else today.year - 1, 10, 1)
    try:
        end = start.replace(year=start.year + 1) - timedelta(days=1)
    except ValueError:  # 29 Feb
        end = start + timedelta(days=364)
    return start, end


# ---------------------------------------------------------------- new season
with st.expander("➕ Add a season", expanded=not seasons):
    if not seasons:
        st.write("Start by creating the **current season**.")
    start_default, end_default = _default_dates()
    with st.form("new_season", clear_on_submit=False):
        c1, c2, c3 = st.columns([1.2, 1, 1])
        label = c1.text_input("Season name", placeholder=f"{start_default.year}/{str(start_default.year + 1)[-2:]}")
        start = c2.date_input("Start date", start_default, format="DD/MM/YYYY")
        end = c3.date_input("End date", end_default, format="DD/MM/YYYY")
        notes = st.text_input("Notes (optional)")
        if st.form_submit_button("Save season", type="primary"):
            run_action(services.create_season, label, start, end, notes, success=f"Season {label.strip()} saved.")

    past_used = services.past_season_count() if seasons else 0
    st.caption(
        "You may also add **one past season**, so you have last year to compare against. "
        + ("You have already added it." if past_used else "")
    )

# ---------------------------------------------------------------- list
if not seasons:
    st.stop()

current = services.current_season()
for s in seasons:
    tag = " · **current**" if current and s.id == current.id else ""
    if s.end_date < s.created_at.date():
        tag += " · past season"
    with st.container(border=True):
        top = st.columns([3, 1])
        top[0].markdown(f"### {s.label}\n{s.start_date:%d %b %Y} → {s.end_date:%d %b %Y}{tag}")
        if s.notes:
            top[0].caption(s.notes)
        if top[1].button("Edit", key=f"edit_{s.id}", use_container_width=True):
            st.session_state["editing_season"] = s.id

        if st.session_state.get("editing_season") == s.id:
            with st.form(f"edit_form_{s.id}"):
                c1, c2, c3 = st.columns([1.2, 1, 1])
                new_label = c1.text_input("Season name", s.label)
                new_start = c2.date_input("Start date", s.start_date, format="DD/MM/YYYY")
                new_end = c3.date_input("End date", s.end_date, format="DD/MM/YYYY")
                new_notes = st.text_input("Notes", s.notes or "")
                b1, b2, b3 = st.columns(3)
                save = b1.form_submit_button("Save changes", type="primary")
                cancel = b2.form_submit_button("Cancel")
                delete = b3.form_submit_button("Delete season")
            if save:
                run_action(services.update_season, s.id, new_label, new_start, new_end, new_notes,
                           success="Season updated.", clear_key="editing_season")
            if cancel:
                st.session_state.pop("editing_season", None)
                st.rerun()
            if delete:
                run_action(services.delete_season, s.id,
                           success=f"Season {s.label} deleted.", clear_key="editing_season")
