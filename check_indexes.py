
from core import db

try:
    indexes = db.query_all("""
        SELECT
            tablename,
            indexname,
            indexdef
        FROM pg_indexes
        WHERE schemaname = 'public'
        ORDER BY tablename, indexname
    """)

    print("\n========== DATABASE INDEXES ==========\n")

    for item in indexes:
        print(item)

finally:
    db.close_pool()
