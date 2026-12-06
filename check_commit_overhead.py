
from time import perf_counter
from core.db import get_pool

pool = get_pool()
conn = pool.getconn()

sql = """
SELECT transaction_id, transaction_time, amount
FROM transactions
WHERE transaction_id > %s
ORDER BY transaction_id
LIMIT 1;
"""

cursor_id = 0
query_times = []
commit_times = []

try:
    print("QUERY VS COMMIT TIME TEST")
    print("=" * 45)

    with conn.cursor() as cur:
        for i in range(5):
            start = perf_counter()

            cur.execute(sql, (cursor_id,))
            row = cur.fetchone()

            query_ms = (perf_counter() - start) * 1000

            start = perf_counter()
            conn.commit()
            commit_ms = (perf_counter() - start) * 1000

            query_times.append(query_ms)
            commit_times.append(commit_ms)

            if row:
                cursor_id = row[0]

            print(
                f"Run {i + 1}: "
                f"Query = {query_ms:.2f} ms | "
                f"Commit = {commit_ms:.2f} ms"
            )

    print("-" * 45)
    print(f"Average query: {sum(query_times) / 5:.2f} ms")
    print(f"Average commit: {sum(commit_times) / 5:.2f} ms")

finally:
    pool.putconn(conn)
