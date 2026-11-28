"""Endpoints de métricas: JSON válido e auditoria negativa de campos vetados."""

import os

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_TESTE = os.environ.get("DB_TESTE") == "1"
pytestmark = pytest.mark.skipif(
    not DB_TESTE, reason="requer PostgreSQL de teste (DB_TESTE=1)"
)

CAMPOS_VETADOS = ["track_id", "session_id", "id_rastreio_local", "embedding"]


def _client():
    from fastapi.testclient import TestClient
    from api.main import app
    return TestClient(app)


def _sem_campos_vetados(dados):
    """Verifica recursivamente que nenhum campo vetado existe na resposta."""
    if isinstance(dados, list):
        for item in dados:
            _sem_campos_vetados(item)
    elif isinstance(dados, dict):
        for campo in CAMPOS_VETADOS:
            assert campo not in dados, f"campo vetado encontrado na resposta: {campo}"


def test_health():
    resp = _client().get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_ocupacao_retorna_json_valido():
    resp = _client().get("/metricas/ocupacao")
    assert resp.status_code == 200
    dados = resp.json()
    assert isinstance(dados, list)
    _sem_campos_vetados(dados)


def test_series_retorna_json_valido():
    resp = _client().get("/metricas/series?zona_id=1")
    assert resp.status_code == 200
    dados = resp.json()
    assert isinstance(dados, list)
    _sem_campos_vetados(dados)


def test_series_inclui_pico_por_periodo():
    """Pico agregado por MAX, sem virar dado por pessoa."""
    resp = _client().get("/metricas/series?zona_id=1&granularidade=minute")
    assert resp.status_code == 200
    dados = resp.json()
    assert dados
    for ponto in dados:
        assert {"periodo", "ocupacao_media", "ocupacao_maxima", "pct_area_media",
                "total_registros"} <= ponto.keys()
        assert isinstance(ponto["ocupacao_maxima"], int)
        assert ponto["ocupacao_maxima"] >= 0
    _sem_campos_vetados(dados)


def test_heatmap_e_dwell_retornam_json_valido():
    cliente = _client()
    for rota in ("/metricas/heatmap", "/metricas/dwell"):
        resp = cliente.get(rota)
        assert resp.status_code == 200
        dados = resp.json()
        assert isinstance(dados, list)
        _sem_campos_vetados(dados)


def test_heatmap_e_dwell_leem_agregados_e_respeitam_periodo():
    import psycopg2

    from db.config import get_dsn

    inicio = "2099-01-01T00:00:00Z"
    conn = psycopg2.connect(get_dsn())
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM cameras ORDER BY id LIMIT 1")
        camera_id = cur.fetchone()[0]
        cur.execute("SELECT id FROM zonas ORDER BY id LIMIT 1")
        zona_id = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO heatmap_densidade_camada "
            "(camera_id, janela_inicio, janela_fim, grade_x, grade_y, contador) "
            "VALUES (%s, %s, '2099-01-01T00:01:00Z', 1, 2, 7)",
            (camera_id, inicio),
        )
        cur.execute(
            "INSERT INTO dwell_agregado_zona "
            "(zona_id, janela_inicio, janela_fim, n_permanencias, soma_segundos) "
            "VALUES (%s, %s, '2099-01-01T00:01:00Z', 3, 120)",
            (zona_id, inicio),
        )
    conn.commit()
    conn.close()

    cliente = _client()
    try:
        heat = cliente.get(f"/metricas/heatmap?inicio={inicio}").json()
        dwell = cliente.get(f"/metricas/dwell?inicio={inicio}").json()
        assert any(p["grade_x"] == 1 and p["contador"] == 7 for p in heat)
        assert any(p["n_permanencias"] == 3 and p["soma_segundos"] == 120 for p in dwell)
        assert cliente.get("/metricas/heatmap?inicio=2100-01-01T00:00:00Z").json() == []
        _sem_campos_vetados(heat)
        _sem_campos_vetados(dwell)
    finally:
        conn = psycopg2.connect(get_dsn())
        with conn.cursor() as cur:
            cur.execute("DELETE FROM heatmap_densidade_camada WHERE janela_inicio >= %s", (inicio,))
            cur.execute("DELETE FROM dwell_agregado_zona WHERE janela_inicio >= %s", (inicio,))
        conn.commit()
        conn.close()


def test_histograma_respeita_periodo_e_mostra_faixas_vazias():
    cliente = _client()
    resp = cliente.get("/metricas/histograma?zona_id=1")
    assert resp.status_code == 200
    assert [i["faixa"] for i in resp.json()] == ["0-25%", "25-50%", "50-75%", "75-100%"]

    futuro = cliente.get("/metricas/histograma?zona_id=1&inicio=2099-01-01T00:00:00Z")
    assert all(i["contagem"] == 0 for i in futuro.json())


def test_histograma_retorna_json_valido():
    resp = _client().get("/metricas/histograma?zona_id=1")
    assert resp.status_code == 200
    dados = resp.json()
    assert isinstance(dados, list)
    for item in dados:
        assert "faixa" in item
        assert "contagem" in item
    _sem_campos_vetados(dados)


def test_cameras_retorna_json_valido():
    resp = _client().get("/config/cameras")
    assert resp.status_code == 200
    dados = resp.json()
    assert isinstance(dados, list)
    _sem_campos_vetados(dados)


def test_zonas_retorna_json_valido():
    resp = _client().get("/config/zonas")
    assert resp.status_code == 200
    dados = resp.json()
    assert isinstance(dados, list)
    _sem_campos_vetados(dados)


def test_auditoria_campos_vetados_em_todas_rotas():
    """Varrer todas as respostas e garantir ausência de campos por-pessoa."""
    client = _client()
    rotas = [
        "/health", "/metricas/ocupacao", "/metricas/series?zona_id=1", "/metricas/histograma?zona_id=1",
        "/metricas/heatmap", "/metricas/dwell", "/config/cameras", "/config/zonas",
    ]
    for rota in rotas:
        resp = client.get(rota)
        assert resp.status_code == 200, f"rota {rota} falhou"
        _sem_campos_vetados(resp.json())
