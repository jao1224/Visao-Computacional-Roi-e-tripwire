# api/db.py — pool de conexões sobre db/config.py
from contextlib import contextmanager

import psycopg2
from psycopg2.pool import ThreadedConnectionPool

from db.config import get_dsn

_pool = None


def _get_pool():
    global _pool
    if _pool is None:
        _pool = ThreadedConnectionPool(1, 20, get_dsn())
    return _pool


@contextmanager
def conexao():
    """Pega uma conexão do pool e devolve mesmo em caso de erro."""
    pool = _get_pool()
    conn = pool.getconn()
    try:
        yield conn
    finally:
        try:
            pool.putconn(conn)
        except Exception:
            conn.close()
