"""WebSocket /ws: payload de ocupação ao vivo e dashboard servido."""

import os

import pytest

DB_TESTE = os.environ.get("DB_TESTE") == "1"
pytestmark = pytest.mark.skipif(
    not DB_TESTE, reason="requer PostgreSQL de teste (DB_TESTE=1)"
)

CAMPOS_VETADOS = ["track_id", "session_id", "id_rastreio_local", "embedding"]


def _app():
    from fastapi.testclient import TestClient
    from api.main import app
    return TestClient(app)


def test_ws_conecta_e_recebe_json():
    client = _app()
    with client.websocket_connect("/ws") as ws:
        msg = ws.receive_json()
        assert isinstance(msg, list)
        if msg:  # se houver zonas cadastradas, valida estrutura
            zona = msg[0]
            for campo in ["zona_id", "codigo_zona", "ocupacao_media", "ocupacao_maxima", "pct_area_media"]:
                assert campo in zona


def test_ws_sem_campos_vetados():
    client = _app()
    with client.websocket_connect("/ws") as ws:
        msg = ws.receive_json()
        for zona in msg:
            for campo in CAMPOS_VETADOS:
                assert campo not in zona


def test_consulta_ws_devolve_ultima_janela_de_cada_zona():
    """O LATERAL LIMIT 1 não pode trocar a janela mais recente por uma antiga."""
    from api.db import conexao
    from api.routers.ws import _consultar_ocupacao

    with conexao() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT zona_id, MAX(janela_fim) FROM metricas_fluxo_zona GROUP BY zona_id"
            )
            esperado = dict(cur.fetchall())

    for linha in _consultar_ocupacao():
        assert linha[6] == esperado[linha[0]]


def test_dashboard_serve_html():
    resp = _app().get("/dashboard/")
    assert resp.status_code == 200
    assert "text/html" in resp.headers["content-type"]
    assert "Ao vivo — por zona" in resp.text


def test_ws_indicado_no_dashboard():
    """O dashboard conecta no /ws (critério 1 do ROADMAP)."""
    html = _app().get("/dashboard/").text
    assert "new WebSocket" in html
    assert "/ws" in html
