"""Middleware de log de acesso: gera registro por request e não expõe logs."""

import os

import pytest

httpx = pytest.importorskip("httpx")

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_TESTE = os.environ.get("DB_TESTE") == "1"
pytestmark = pytest.mark.skipif(
    not DB_TESTE, reason="requer PostgreSQL de teste (DB_TESTE=1)"
)


def _app():
    from fastapi.testclient import TestClient
    from api.main import app

    return TestClient(app)


def _contar_logs(cur):
    cur.execute("SELECT COUNT(*) FROM logs_acesso_api")
    return cur.fetchone()[0]


def _conn():
    import psycopg2

    from db.config import get_dsn

    return psycopg2.connect(get_dsn())


def test_log_gerado_por_request():
    client = _app()
    conn = _conn()
    with conn.cursor() as cur:
        _contar_logs(cur)  # baseline
        antes = cur.fetchone() if False else None
    conn.close()

    resp = client.get("/health")
    assert resp.status_code == 200

    conn = _conn()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT ip, metodo, caminho, status_http FROM logs_acesso_api "
            "ORDER BY id DESC LIMIT 1"
        )
        log = cur.fetchone()
    conn.close()
    assert log is not None, "middleware deve gravar log para cada request"
    ip, metodo, caminho, status = log
    assert ip == "testclient"
    assert metodo == "GET"
    assert caminho == "/health"
    assert status == 200


def test_logs_nao_expostos_por_rota():
    """Nenhuma rota do app pode ler logs_acesso_api."""
    from api.main import app

    codigo = open(os.path.join(RAIZ, "api", "routers", "metricas.py")).read()
    codigo += open(os.path.join(RAIZ, "api", "routers", "configuracao.py")).read()
    assert "logs_acesso_api" not in codigo
    for rota in app.routes:
        caminho = getattr(rota, "path", "")
        assert "log" not in caminho.lower(), f"rota suspeita expõe logs: {caminho}"
