# 05-02 — Séries temporais, histograma e Chart.js via CDN

**Status:** implementado
**Data:** 2026-11-27

## Entregas
- `api/dashboard/app.js` — carrega zonas via /config/zonas, busca séries e histograma nos endpoints da Fase 4, renderiza com Chart.js
- `api/dashboard/index.html` — atualizado com seções "Séries Temporais" e "Histograma", filtros de período/granularidade, Chart.js via cdn.jsdelivr.net/npm/chart.js
- `tests/test_dashboard_series.py` — app.js existe, usa endpoints corretos, CDN presente no HTML, filtros de período presentes

## Desvios do plano
- Nenhum. Chart.js carregado via CDN sem build Node.

## Verificação
- 56 passed, 18 skipped (4 novos de séries/CDN/filtro)
