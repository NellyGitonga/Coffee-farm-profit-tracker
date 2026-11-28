"""Single-farmer password login.

The password is never stored, only a salted PBKDF2 hash in secrets:
    [auth]
    password_hash = "pbkdf2_sha256$600000$<salt hex>$<hash hex>"
Create it with:  python -m scripts.set_password
"""

from __future__ import annotations

import hashlib
import hmac
import os
import time

ITERATIONS = 600_000


def hash_password(password: str, iterations: int = ITERATIONS) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt_hex, hash_hex = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), int(iterations))
        return hmac.compare_digest(digest.hex(), hash_hex)
    except (ValueError, AttributeError):
        return False


def get_password_hash() -> str | None:
    from core.db import read_secret

    return read_secret("auth", "password_hash")


def login_gate() -> bool:
    """Show the login form until the right password is entered. Returns True when logged in."""
    import streamlit as st

    from core.db import is_offline_mode

    if st.session_state.get("logged_in"):
        return True

    stored = get_password_hash()
    if not stored:
        if is_offline_mode():
            return True  # the laptop's own offline copy; the device itself is the lock
        st.title("☕ Coffee Profit Tracker")
        st.error("No password has been set, so the app is locked.")
        st.markdown("Set one by running `python -m scripts.set_password` on the laptop, "
                    "or add `[auth] password_hash` to the app's secrets on Streamlit Community Cloud.")
        return False

    st.title("☕ Coffee Profit Tracker")
    with st.form("login"):
        pw = st.text_input("Password", type="password")
        ok = st.form_submit_button("Log in", type="primary")
    if ok:
        if verify_password(pw, stored):
            st.session_state["logged_in"] = True
            st.session_state.pop("_failed_logins", None)
            st.rerun()
        else:
            fails = st.session_state.get("_failed_logins", 0) + 1
            st.session_state["_failed_logins"] = fails
            time.sleep(min(fails, 5))  # slow down guessing
            st.error("Wrong password.")
    return False
