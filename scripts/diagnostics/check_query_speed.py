
from dotenv import load_dotenv
from pathlib import Path
from time import perf_counter
from core.db import query_one

load_dotenv(Path(".env"))

sql = """
SELECT transaction_id, transaction_time, amount
FROM transactions
WHERE transaction_id > %s
ORDER BY transaction_id
LIMIT 1;
"""

print("PRODUCER QUERY SPEED TEST")
print("=" * 40)

cursor = 0
times = []

for i in range(5):
    start = perf_counter()

    result = query_one(sql, (cursor,))

    elapsed = (perf_counter() - start) * 1000
    times.append(elapsed)

    if result:
        cursor = result["transaction_id"]

    print(f"Run {i + 1}: {elapsed:.2f} ms")

print("-" * 40)
print(f"Average: {sum(times) / len(times):.2f} ms")
