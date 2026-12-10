import psycopg2
from getpass import getpass
url = getpass("Enter sentinel-migration-run connection string: ")
conn = psycopg2.connect(url, connect_timeout=15)
try:
    with conn.cursor() as cur:
        print("\n========== CONSTRAINTS ==========")
        cur.execute("""
            SELECT
                tc.table_name,
                tc.constraint_name,
                tc.constraint_type,
                cc.check_clause
            FROM information_schema.table_constraints tc
            LEFT JOIN information_schema.check_constraints cc
                ON tc.constraint_name = cc.constraint_name
            WHERE tc.table_schema = 'public'
              AND tc.table_name IN (
                  'transactions',
                  'fraud_predictions',
                  'users',
                  'audit_log',
                  'app_settings'
              )
            ORDER BY tc.table_name, tc.constraint_type;
        """)
        for row in cur.fetchall():
            print(row)
        print("\n========== INDEXES ==========")
        cur.execute("""
            SELECT tablename, indexname, indexdef
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND tablename IN (
                  'transactions',
                  'fraud_predictions',
                  'users',
                  'audit_log',
                  'app_settings'
              )
            ORDER BY tablename, indexname;
        """)
        for row in cur.fetchall():
            print(row)
        print("\n========== INSPECTION COMPLETE ==========")
finally:
    conn.close()
