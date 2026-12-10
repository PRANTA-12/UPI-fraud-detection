
from core import db

try:
    tables = [
        "transactions",
        "fraud_predictions",
        "users",
        "app_settings",
        "audit_log",
        "playing_with_neon",
    ]

    print("\n========== EXISTING RECORD COUNTS ==========\n")

    for table in tables:
        result = db.query_one(f"SELECT COUNT(*) AS total FROM {table}")
        print(f"{table}: {result['total']} records")

    print("\n========== LATEST PREDICTIONS VIEW ==========\n")

    view = db.query_one("""
        SELECT pg_get_viewdef(
            'public.latest_predictions'::regclass,
            true
        ) AS definition
    """)

    print(view["definition"])

finally:
    db.close_pool()
