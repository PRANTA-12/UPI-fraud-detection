
from core import db

try:
    constraints = db.query_all("""
        SELECT
            tc.table_name,
            tc.constraint_name,
            tc.constraint_type,
            kcu.column_name
        FROM information_schema.table_constraints tc
        LEFT JOIN information_schema.key_column_usage kcu
            ON tc.constraint_name = kcu.constraint_name
            AND tc.table_schema = kcu.table_schema
        WHERE tc.table_schema = 'public'
        ORDER BY tc.table_name, tc.constraint_name
    """)

    print("\n========== DATABASE CONSTRAINTS ==========\n")

    for item in constraints:
        print(item)

finally:
    db.close_pool()
