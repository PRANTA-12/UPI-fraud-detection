"""Re-queue dead-lettered messages (failure recovery).

    python -m streaming.replay_dlq --limit 100            # move up to 100 DLQ messages back onto the stream
    python -m streaming.replay_dlq --dry-run              # just show what would be replayed

Replay is safe: the consumer is idempotent (key "<transaction_id>:<model_version>"), so a message that was
actually scored in the meantime becomes a harmless duplicate. Genuinely malformed (poison) messages will
simply land in the DLQ again - fix the producer, not the replay.
"""
from __future__ import annotations

import argparse
import logging
import time

from core.config import Settings, get_settings
from core.logging_config import setup_logging
from core.redis_client import get_sync_redis


log = logging.getLogger("replay_dlq")


def replay(r, s: Settings | None = None, limit: int = 100, dry_run: bool = False) -> int:
    s = s or get_settings()
    entries = r.xrange(s.dlq_stream_name, count=limit)
    moved = 0
    for dlq_id, fields in entries:
        data = fields.get("data")
        if not data:                                   # nothing to restore; drop the empty husk
            if not dry_run:
                r.xdel(s.dlq_stream_name, dlq_id)
            continue
        if not dry_run:

            r.xadd(s.stream_name, {"data": data, "enqueued_at_ms": str(int(time.time() * 1000))},
                   maxlen=s.stream_maxlen, approximate=True)
            r.xdel(s.dlq_stream_name, dlq_id)
        moved += 1
    return moved


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    setup_logging(get_settings().log_level)
    n = replay(get_sync_redis(), limit=a.limit, dry_run=a.dry_run)
    print(f"{'would replay' if a.dry_run else 'replayed'} {n} message(s)")
