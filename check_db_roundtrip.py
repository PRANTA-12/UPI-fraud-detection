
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

try:
    print("DIRECT PRODUCER QUERY TEST")
    print("=" * 40)

    cursor_id = 0
    times = []

    with conn.cursor() as cur:
        for i in range(5):
            start = perf_counter()

            cur.execute(sql, (cursor_id,))
            row = cur.fetchone()

            elapsed = (perf_counter() - start) * 1000
            times.append(elapsed)

            if row:
                cursor_id = row[0]

            print(f"Run {i + 1}: {elapsed:.2f} ms")

    conn.rollback()

    print("-" * 40)
    print(f"Average: {sum(times) / len(times):.2f} ms")

finally:
    pool.putconn(conn)
