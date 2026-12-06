import sys
from pathlib import Path

# Add the project root to Python's import path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import getpass
import bcrypt
from core import db

username = "admin"
password = getpass.getpass("Enter a NEW admin password: ")

if len(password) < 12:
    raise SystemExit("Password must contain at least 12 characters.")

password_hash = bcrypt.hashpw(
    password.encode("utf-8"),
    bcrypt.gensalt(rounds=12)
).decode("utf-8")

try:
    updated = db.execute(
        """
        UPDATE public.users
        SET password_hash = %s,
            role = 'admin',
            active = TRUE
        WHERE username = %s
        """,
        (password_hash, username)
    )

    print("SUCCESS: Admin password updated." if updated == 1
          else "ERROR: Admin account not found.")

except Exception as exc:
    print("Database update failed:", type(exc).__name__)
finally:
    db.close_pool()