"""Dashboard de séries: app.js usa endpoints da Fase 4, Chart.js via CDN, sem build."""

from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
APP_JS = RAIZ / "api" / "dashboard" / "app.js"
INDEX = RAIZ / "api" / "dashboard" / "index.html"


def test_appjs_existe_e_sem_build():
    assert APP_JS.exists(), "api/dashboard/app.js deve existir"
    assert not (RAIZ / "package.json").exists(), "sem package.json (sem build Node)"
    assert not (RAIZ / "node_modules").exists(), "sem node_modules"


def test_appjs_usa_endpoints_da_fase4():
    codigo = APP_JS.read_text(encoding="utf-8")
    for endpoint in ["/metricas/series", "/metricas/histograma", "/config/zonas"]:
        assert endpoint in codigo, f"app.js deve chamar {endpoint}"


def test_index_carrega_chartjs_cdn():
    html = INDEX.read_text(encoding="utf-8")
    assert "cdn.jsdelivr.net/npm/chart.js" in html, "Chart.js deve vir via CDN jsDelivr"
    assert "/dashboard/app.js" in html, "index deve carregar app.js"
    assert "chart-series" in html and "chart-hist" in html


def test_index_tem_filtro_de_periodo():
    html = INDEX.read_text(encoding="utf-8")
    assert "inicio-input" in html and "fim-input" in html
    assert "gran-select" in html
