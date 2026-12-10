"""Create a user, or reset a password / role.

    python scripts/create_user.py alice --role analyst            # prompts for the password (hidden)
    python scripts/create_user.py admin --role admin --update     # reset an existing user's password
"""
import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import db  # noqa: E402
from core.security import hash_password  # noqa: E402

MIN_LEN = 10


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("username")
    ap.add_argument("--role", choices=["viewer", "analyst", "admin"], default="viewer")
    ap.add_argument("--update", action="store_true", help="update the password/role if the user already exists")
    a = ap.parse_args()
    pw = getpass.getpass("Password: ")
    if len(pw) < MIN_LEN or pw != getpass.getpass("Repeat password: "):
        print(f"Passwords must match and be at least {MIN_LEN} characters.", file=sys.stderr)
        return 1
    h = hash_password(pw)
    if a.update:
        n = db.execute("UPDATE users SET password_hash=%s, role=%s, active=true WHERE username=%s", (h, a.role, a.username))
        print("updated" if n else "no such user", a.username)
        return 0 if n else 1
    n = db.execute("INSERT INTO users (username, password_hash, role) VALUES (%s,%s,%s) ON CONFLICT (username) DO NOTHING",
                   (a.username, h, a.role))
    print("created" if n else "user already exists (use --update)", a.username)
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main())
