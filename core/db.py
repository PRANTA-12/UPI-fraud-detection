"""PostgreSQL access: one pooled connection factory, parameterised queries only."""
from __future__ import annotations

import socket
import threading
from contextlib import contextmanager
from urllib.parse import urlparse

import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

from core.config import get_settings

_pool: ThreadedConnectionPool | None = None
_lock = threading.Lock()


def connect_kwargs(with_timeout: bool = True) -> dict:
    """Extra libpq options shared by the app pool and Alembic.

    DB_FORCE_IPV4=true pins the connection to the host's IPv4 address (the original `hostaddr` workaround
    for networks with broken IPv6). The hostname is kept for TLS verification. Off by default.
    """
    s = get_settings()
    kw: dict = {"connect_timeout": 15}
    if with_timeout:                         # migrations disable it: index builds / backfills may be slow
        kw["options"] = f"-c statement_timeout={int(s.db_statement_timeout_ms)}"
    if s.db_force_ipv4:
        parsed = urlparse(s.dsn)
        if parsed.hostname:
            infos = socket.getaddrinfo(parsed.hostname, parsed.port or 5432, family=socket.AF_INET,
                                       type=socket.SOCK_STREAM)
            kw["hostaddr"] = infos[0][4][0]
    return kw


def get_pool() -> ThreadedConnectionPool:
    global _pool
    with _lock:
        if _pool is None:
            s = get_settings()
            _pool = ThreadedConnectionPool(1, s.db_pool_max, s.dsn, **connect_kwargs())
        return _pool


def close_pool() -> None:
    global _pool
    with _lock:
        if _pool is not None:
            _pool.closeall()
            _pool = None


@contextmanager
def get_conn():
    """Yield a pooled connection; commit on success, roll back on error, discard broken connections."""
    pool = get_pool()
    conn = pool.getconn()
    if conn.closed:                          # stale connection left in the pool: replace it once
        pool.putconn(conn, close=True)
        conn = pool.getconn()
    discard = False
    try:
        yield conn
        conn.commit()
    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        discard = True
        _safe_rollback(conn)
        raise
    except Exception:
        _safe_rollback(conn)
        raise
    finally:
        pool.putconn(conn, close=discard or bool(conn.closed))


def _safe_rollback(conn) -> None:
    if not conn.closed:
        try:
            conn.rollback()
        except psycopg2.Error:
            pass


def query_all(sql: str, params=None) -> list[dict]:
    with get_conn() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]


def query_one(sql: str, params=None) -> dict | None:
    rows = query_all(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params=None) -> int:
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.rowcount


def ping() -> bool:
    try:
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT 1")
            return cur.fetchone()[0] == 1
    except psycopg2.Error:
        return False
