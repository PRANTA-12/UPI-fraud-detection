"""Tiny in-process TTL cache (protects PostgreSQL from dashboard refresh storms).

Bounded: expired entries are purged and the store never exceeds MAX_ENTRIES, so callers that pass
many distinct date ranges cannot grow memory without limit.
"""
import threading
import time
from functools import wraps

MAX_ENTRIES = 512
_store: dict = {}
_lock = threading.Lock()


def _purge(now: float) -> None:
    for k in [k for k, (t, _v, ttl) in _store.items() if now - t >= ttl]:
        del _store[k]
    while len(_store) >= MAX_ENTRIES:            # drop the oldest entries
        del _store[min(_store, key=lambda k: _store[k][0])]


def ttl_cache(seconds: float):
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            key = (fn.__module__, fn.__name__, args, tuple(sorted(kwargs.items())))
            now = time.monotonic()
            with _lock:
                hit = _store.get(key)
                if hit and now - hit[0] < seconds:
                    return hit[1]
            value = fn(*args, **kwargs)
            with _lock:
                _purge(now)
                _store[key] = (now, value, seconds)
            return value
        return wrapper
    return deco


def clear_cache() -> None:
    with _lock:
        _store.clear()
