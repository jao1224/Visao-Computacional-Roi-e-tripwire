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
    rotas = ["/health", "/metricas/ocupacao", "/config/cameras", "/config/zonas"]
    for rota in rotas:
        resp = client.get(rota)
        assert resp.status_code == 200, f"rota {rota} falhou"
        _sem_campos_vetados(resp.json())
