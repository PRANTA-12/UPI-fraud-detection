import psycopg2
from getpass import getpass
url = getpass("Enter sentinel-migration-run connection string: ")
conn = psycopg2.connect(url, connect_timeout=15)
try:
    with conn.cursor() as cur:
        tables = [
            "transactions",
            "fraud_predictions",
            "users",
            "audit_log",
            "app_settings"
        ]
        for table in tables:
            print(f"\n========== {table.upper()} ==========")
            cur.execute("""
                SELECT column_name, data_type, is_nullable,
                       column_default
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = %s
                ORDER BY ordinal_position;
            """, (table,))
            for row in cur.fetchall():
                print(row)
        print("\n========== LATEST_PREDICTIONS VIEW ==========")
        cur.execute("""
            SELECT pg_get_viewdef(
                'public.latest_predictions'::regclass, true
            );
        """)
        print(cur.fetchone()[0])
        print("\n========== INSPECTION COMPLETE ==========")
finally:
    conn.close()
