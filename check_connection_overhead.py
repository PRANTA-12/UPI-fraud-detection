from time import perf_counter
from core.db import get_pool

pool = get_pool()
conn = pool.getconn()

try:
    print("CONNECTION HEALTH CHECK TEST")
    print("=" * 40)

    times = []

    with conn.cursor() as cur:
        for i in range(5):
            start = perf_counter()

            cur.execute("SELECT 1")
            cur.fetchone()

            elapsed = (perf_counter() - start) * 1000
            times.append(elapsed)

            print(f"Run {i + 1}: {elapsed:.2f} ms")

    conn.rollback()

    print("-" * 40)
    print(f"Average: {sum(times) / len(times):.2f} ms")

finally:
    pool.putconn(conn)