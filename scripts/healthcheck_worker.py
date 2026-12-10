"""Container health check for the stream workers: exits 0 only if a fresh heartbeat exists.

    python scripts/healthcheck_worker.py consumer|producer
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.redis_client import get_sync_redis  # noqa: E402
from streaming.common import read_heartbeats  # noqa: E402

MAX_AGE_S = 15


def main(role: str) -> int:
    try:
        beats = read_heartbeats(get_sync_redis(), role)
    except Exception as e:  # Redis unreachable
        print(f"unhealthy: {type(e).__name__}", file=sys.stderr)
        return 1
    # every replica shares the Redis key space, so require *any* fresh beat for this role
    return 0 if any(b["age_s"] < MAX_AGE_S for b in beats) else 1


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("consumer", "producer"):
        sys.exit("usage: healthcheck_worker.py consumer|producer")
    sys.exit(main(sys.argv[1]))
