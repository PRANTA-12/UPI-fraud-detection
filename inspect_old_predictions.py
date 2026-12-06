import psycopg2
from getpass import getpass
url = getpass("Enter sentinel-migration-run connection string: ")
conn = psycopg2.connect(url, connect_timeout=15)
try:
    with conn.cursor() as cur:
        cur.execute("""
            SELECT
                prediction_id,
                transaction_id,
                fraud_probability,
                predicted_class,
                model_name,
                model_version,
                risk_level,
                source,
                status,
                inference_ms,
                latency_ms,
                prediction_time,
                processed_at
            FROM fraud_predictions
            WHERE model_version IS NULL
               OR risk_level IS NULL
               OR source IS NULL
               OR inference_ms IS NULL
               OR latency_ms IS NULL
            ORDER BY prediction_id
            LIMIT 20;
        """)
        rows = cur.fetchall()
        print("\n========== OLDER PREDICTION RECORDS ==========")
        for row in rows:
            print(row)
        print("\nRecords displayed:", len(rows))
finally:
    conn.close()
