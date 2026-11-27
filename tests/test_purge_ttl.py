"""Purge de retenção (TTL): remove antigos, preserva recentes, idempotente."""

import os

import pytest

DB_TESTE = os.environ.get("DB_TESTE") == "1"
pytestmark = pytest.mark.skipif(
    not DB_TESTE, reason="requer PostgreSQL de teste (DB_TESTE=1)"
)


def _conn():
    import psycopg2

    from db.config import get_dsn

    return psycopg2.connect(get_dsn())


def _inserir_log(cur, dias_atras):
    cur.execute(
        "INSERT INTO logs_acesso_api (ip, data_hora, metodo, caminho, status_http) "
        "VALUES ('127.0.0.1', NOW() - (%s || ' days')::interval, 'GET', '/health', 200)",
        (str(dias_atras),),
    )


def _contar(cur, tabela="logs_acesso_api"):
    cur.execute(f"SELECT COUNT(*) FROM {tabela}")
    return cur.fetchone()[0]


def test_purge_remove_antigos_e_preserva_recentes():
    from scripts.purge_ttl import purge

    conn = _conn()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM logs_acesso_api")
        _inserir_log(cur, 200)  # expirado
        _inserir_log(cur, 1)  # recente
    conn.commit()

    purge()

    conn = _conn()
    with conn.cursor() as cur:
        assert _contar(cur) == 1  # só o recente sobrevive
        cur.execute("SELECT data_hora FROM logs_acesso_api")
        dias = (cur.fetchone() is not None)
    conn.close()
    assert dias


def test_logs_retenidos_ate_180_dias():
    """Registro de log com 100 dias permanece (Marco Civil manda reter 6 meses)."""
    from scripts.purge_ttl import purge

    conn = _conn()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM logs_acesso_api")
        _inserir_log(cur, 100)
    conn.commit()

    purge()

    conn = _conn()
    with conn.cursor() as cur:
        assert _contar(cur) == 1
        cur.execute("DELETE FROM logs_acesso_api WHERE ip = '127.0.0.1'")
    conn.commit()
    conn.close()


def test_purge_idempotente():
    from scripts.purge_ttl import purge

    conn = _conn()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM logs_acesso_api")
        _inserir_log(cur, 200)
    conn.commit()

    purge()
    removidos_2a = purge()  # segunda rodada

    assert removidos_2a["logs_acesso_api"] == 0


def test_dry_run_nao_remove():
    from scripts.purge_ttl import purge

    conn = _conn()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM logs_acesso_api")
        _inserir_log(cur, 200)
    conn.commit()

    expirados = purge(dry_run=True)

    conn = _conn()
    with conn.cursor() as cur:
        assert _contar(cur) == 1  # nada foi removido
        cur.execute("DELETE FROM logs_acesso_api WHERE ip = '127.0.0.1'")
    conn.commit()
    conn.close()
    assert expirados["logs_acesso_api"] == 1
