import getpass
import sys
sys.path.insert(0, "/app")
import bcrypt
from core import db
username = "admin"
password = getpass.getpass("Enter a NEW admin password: ")
confirm = getpass.getpass("Confirm admin password: ")
if len(password) < 12:
    raise SystemExit("Password must contain at least 12 characters.")
if len(password.encode("utf-8")) > 72:
    raise SystemExit("Password must not exceed 72 UTF-8 bytes.")
if password != confirm:
    raise SystemExit("Passwords do not match.")
password_hash = bcrypt.hashpw(
    password.encode("utf-8"),
    bcrypt.gensalt(rounds=12)
).decode("utf-8")
try:
    inserted = db.execute(
        """
        INSERT INTO public.users (username, password_hash, role, active)
        VALUES (%s, %s, 'admin', TRUE)
        ON CONFLICT (username) DO NOTHING
        """,
        (username, password_hash)
    )
    if inserted == 1:
        print("SUCCESS: Admin account created.")
    else:
        print("Admin account already exists. No password was changed.")
    account = db.query_one(
        "SELECT username, role, active FROM public.users WHERE username = %s",
        (username,)
    )
    if account:
        print("Username:", account["username"])
        print("Role:", account["role"])
        print("Active:", account["active"])
finally:
    db.close_pool()
