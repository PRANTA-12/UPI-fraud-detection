import psycopg2
from getpass import getpass
url = getpass("Paste sentinel-migration-run connection string: ")
try:
    conn = psycopg2.connect(url, connect_timeout=15)
    with conn.cursor() as cur:
        print("\n===== DATABASE TABLES =====")
        cur.execute("""
            SELECT tablename
            FROM pg_tables
            WHERE schemaname = 'public'
            ORDER BY tablename;
        """)
        for row in cur.fetchall():
            print(row[0])
        print("\n===== ALEMBIC REVISION =====")
        cur.execute("SELECT version_num FROM alembic_version;")
        print(cur.fetchall())
        print("\n===== DATA COUNTS =====")
        for table in [
            "transactions",
            "fraud_predictions",
            "users",
            "audit_log",
            "app_settings",
            "playing_with_neon"
        ]:
            cur.execute(f'SELECT COUNT(*) FROM public."{table}"')
            print(f"{table}: {cur.fetchone()[0]} rows")
    conn.close()
    print("\nDATABASE CHECK COMPLETE")
except Exception as e:
    print("\nCONNECTION ERROR:", type(e).__name__, str(e))
