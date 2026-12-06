"""PostgreSQL access: one pooled connection factory, parameterised queries only."""
from __future__ import annotations

import threading
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

from core.config import get_settings

_pool: ThreadedConnectionPool | None = None
_lock = threading.Lock()



def get_pool() -> ThreadedConnectionPool:
    global _pool

    with _lock:
        if _pool is None:
            s = get_settings()

            # Resolve an IPv4 address for cloud PostgreSQL services.
            import socket

            addresses = socket.getaddrinfo(
                s.db_host,
                s.db_port,
                family=socket.AF_INET,
                type=socket.SOCK_STREAM,
            )

            if not addresses:
                raise RuntimeError("Could not resolve PostgreSQL IPv4 address")

            ipv4_address = addresses[0][4][0]

            _pool = ThreadedConnectionPool(
                1,
                s.db_pool_max,
                s.dsn,
                connect_timeout=15,
                hostaddr=ipv4_address,
            )

        return _pool



def close_pool() -> None:
    global _pool
    with _lock:
        if _pool is not None:
            _pool.closeall()
            _pool = None





@contextmanager
def get_conn():
    pool = get_pool()
    conn = None
    discard = False

    # Get a usable connection without an extra SELECT 1.
    for attempt in range(2):
        conn = pool.getconn()

        if not conn.closed:
            break

        pool.putconn(conn, close=True)
        conn = None

        if attempt == 1:
            raise psycopg2.InterfaceError(
                "Could not obtain an open database connection"
            )

    try:
        yield conn
        conn.commit()

    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        discard = True
        if conn is not None and not conn.closed:
            try:
                conn.rollback()
            except psycopg2.Error:
                pass
        raise

    except Exception:
        if conn is not None and not conn.closed:
            try:
                conn.rollback()
            except psycopg2.Error:
                pass
        raise

    finally:
        if conn is not None:
            pool.putconn(
                conn,
                close=discard or bool(conn.closed)
            )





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
