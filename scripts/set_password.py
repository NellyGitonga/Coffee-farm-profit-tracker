"""Set (or change) the app login password.

Run from the project folder:   python -m scripts.set_password

Writes only a salted hash to .streamlit/secrets.toml. Copy the printed
[auth] line into Streamlit Community Cloud -> app -> Settings -> Secrets too.
"""

import getpass
import re

from core.auth import hash_password
from core.db import SECRETS_FILE


def main() -> int:
    pw = getpass.getpass("New password (at least 8 characters): ")
    if len(pw) < 8:
        print("Too short. Nothing changed.")
        return 1
    if getpass.getpass("Type it again: ") != pw:
        print("The two passwords didn't match. Nothing changed.")
        return 1

    line = f'password_hash = "{hash_password(pw)}"'
    text = SECRETS_FILE.read_text(encoding="utf-8") if SECRETS_FILE.exists() else ""
    if re.search(r"(?m)^password_hash\s*=.*$", text):
        text = re.sub(r"(?m)^password_hash\s*=.*$", line, text)
    elif "[auth]" in text:
        text = text.replace("[auth]", f"[auth]\n{line}", 1)
    else:
        text = text.rstrip() + f"\n\n[auth]\n{line}\n"
    SECRETS_FILE.parent.mkdir(exist_ok=True)
    SECRETS_FILE.write_text(text, encoding="utf-8")

    print(f"Password saved to {SECRETS_FILE}.")
    print("For Streamlit Community Cloud, add these lines to the app's Secrets:\n")
    print(f"[auth]\n{line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
