"""Small Streamlit helpers shared by the pages."""

from __future__ import annotations

import streamlit as st

from core import services


def season_picker(label: str = "Season", key: str = "season_id"):
    """Sidebar season selector shared by all pages. Returns the Season or None."""
    seasons = services.list_seasons()
    if not seasons:
        st.info("Create your first season on the **Seasons** page to get started.")
        st.page_link("views/seasons.py", label="Go to Seasons", icon="📅")
        st.stop()

    ids = [s.id for s in seasons]
    if st.session_state.get(key) not in ids:
        current = services.current_season()
        st.session_state[key] = current.id if current else ids[0]

    by_id = {s.id: s for s in seasons}
    chosen = st.sidebar.selectbox(
        label, ids, key=key,
        format_func=lambda i: f"{by_id[i].label}  ({by_id[i].start_date:%b %Y} – {by_id[i].end_date:%b %Y})",
    )
    return by_id[chosen]


def flash(message: str, kind: str = "success") -> None:
    """Show a message after the next rerun (survives st.rerun())."""
    st.session_state["_flash"] = (kind, message)


def show_flash() -> None:
    item = st.session_state.pop("_flash", None)
    if item:
        kind, message = item
        getattr(st, kind)(message)


def run_action(fn, *args, success: str | None = None, clear_key: str | None = None, **kwargs) -> bool:
    """Call a services write; show validation errors inline. Reruns on success.

    clear_key: a session_state key to remove on success (e.g. "which row is being edited").
    """
    try:
        fn(*args, **kwargs)
    except services.ValidationError as exc:
        st.error(str(exc))
        return False
    if clear_key:
        st.session_state.pop(clear_key, None)
    if success:
        flash(success)
    st.rerun()
    return True
