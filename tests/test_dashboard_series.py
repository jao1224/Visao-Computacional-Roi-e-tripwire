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


def test_index_nao_gera_404_de_favicon():
    assert 'rel="icon"' in INDEX.read_text(encoding="utf-8")


def test_index_stale_considera_idade_da_janela():
    html = INDEX.read_text(encoding="utf-8")
    assert "STALE_DADOS_SEG" in html
    assert "dataset.janela" in html


def test_appjs_preenche_filtro_em_hora_local():
    assert "toLocaleString('sv-SE')" in APP_JS.read_text(encoding="utf-8")


def test_frescor_tem_um_unico_escritor():
    """renderizar() e o intervalo do stale não podem disputar o mesmo texto."""
    html = INDEX.read_text(encoding="utf-8")
    assert "atualizarFrescor();" in html
    assert html.count("janela fechada há") == 1
    assert "⚠ dado com" not in html
    assert "⚠ último dado" in html


def test_renderizar_nao_recria_o_frescor():
    """Recriar o nó reinicia a animação do pontinho a cada mensagem do WS."""
    html = INDEX.read_text(encoding="utf-8")
    assert "card.querySelector('.frescor').dataset.janela" in html
    assert "firstChild.nodeValue" in html


def test_graficos_atualizam_quando_fecha_janela():
    """O WS deve redesenhar série e histograma ao ver uma janela nova."""
    html = INDEX.read_text(encoding="utf-8")
    assert "janelasVistas" in html
    assert "assinatura !== janelasVistas" in html
    assert "atualizarSeries();" in html


def test_fim_padrao_nao_congela_a_serie():
    """Fim fixo descarta janela nova; só respeitar fim quando o usuário o editou."""
    codigo = APP_JS.read_text(encoding="utf-8")
    assert "filtroManual" in codigo
    assert "if (filtroManual && fim)" in codigo
    assert "document.getElementById('fim-input').value = local(new Date())" in codigo


def test_granularidade_padrao_e_minuto():
    """Janela de 60 s: minuto mostra cada janela; hora achata tudo num ponto."""
    html = INDEX.read_text(encoding="utf-8")
    assert '<option value="minute" selected>' in html
    assert '<option value="hour" selected>' not in html


def test_card_mostra_maximo_e_media():
    """Máxima observada e média temporal são números diferentes e complementares."""
    html = INDEX.read_text(encoding="utf-8")
    assert "pessoas na janela" in html
    assert "card.querySelector('.ocupacao').firstChild.nodeValue = z.ocupacao_maxima;" in html
    assert "z.ocupacao_media" in html


def test_histograma_usa_o_mesmo_filtro_da_serie():
    """Sem período, o histograma parecia congelado mesmo com janelas novas."""
    codigo = APP_JS.read_text(encoding="utf-8")
    assert "function paramsPeriodo(zona)" in codigo
    assert "/metricas/histograma?${paramsPeriodo(zona)}" in codigo


def test_serie_mostra_pico_e_area():
    """Média esconde picos; área já vinha no JSON mas era ignorada pelo gráfico."""
    codigo = APP_JS.read_text(encoding="utf-8")
    assert "d.ocupacao_maxima" in codigo
    assert "d.pct_area_media" in codigo
    assert "yAxisID: 'yArea'" in codigo
    assert "display: true, onClick: () => false" in codigo
    assert "média, pico e área ocupada" in INDEX.read_text(encoding="utf-8")


def test_extras_ocultos_por_padrao_com_botao():
    """Pico e área só aparecem quando o usuário pedir; estado sobrevive ao redraw."""
    codigo = APP_JS.read_text(encoding="utf-8")
    html = INDEX.read_text(encoding="utf-8")
    assert "let extrasVisiveis = false;" in codigo
    assert "function alternarExtras()" in codigo
    assert codigo.count("chartSerie.setDatasetVisibility(1, extrasVisiveis)") == 2
    assert codigo.count("chartSerie.setDatasetVisibility(2, extrasVisiveis)") == 2
    assert 'id="toggle-extras"' in html
    assert 'onclick="alternarExtras()"' in html
    assert "Mostrar pico e área" in html
    # Escondidas também na legenda, senão parecem ativas; cache não pode servir JS antigo.
    assert "filter: item => item.datasetIndex === 0 || extrasVisiveis" in codigo
    assert "/dashboard/app.js?v=" in html
    assert "no-store" in (RAIZ / "api" / "main.py").read_text(encoding="utf-8")
