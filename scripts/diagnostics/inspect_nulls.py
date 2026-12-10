import psycopg2
from getpass import getpass
url = getpass("Enter sentinel-migration-run connection string: ")
conn = psycopg2.connect(url, connect_timeout=15)
try:
    with conn.cursor() as cur:
        checks = {
            "transactions": [
                "transaction_time", "amount",
                *[f"v{i}" for i in range(1, 29)]
            ],
            "fraud_predictions": [
                "transaction_id", "fraud_probability",
                "predicted_class", "model_name",
                "threshold", "model_version",
                "risk_level", "source", "status",
                "processed_at", "inference_ms", "latency_ms"
            ],
            "users": [
                "username", "password_hash", "role",
                "active", "created_at"
            ],
            "audit_log": [
                "action", "detail", "created_at"
            ]
        }
        print("\n========== NULL VALUE AUDIT ==========")
        for table, columns in checks.items():
            print(f"\n--- {table} ---")
            for column in columns:
                query = (
                    f'SELECT COUNT(*) FROM public."{table}" '
                    f'WHERE "{column}" IS NULL'
                )
                cur.execute(query)
                print(f"{column}: {cur.fetchone()[0]} NULL values")
        print("\n========== NULL AUDIT COMPLETE ==========")
finally:
    conn.close()
