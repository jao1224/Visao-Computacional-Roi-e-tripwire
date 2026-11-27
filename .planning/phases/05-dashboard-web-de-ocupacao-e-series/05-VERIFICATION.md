# Phase 5 — Verificação (goal-backward)

**Data:** 2026-11-27
**Branch:** implementacao-do-banco-de-dados
**Método:** cada critério de sucesso do ROADMAP confrontado com evidência no código e testes.

## Critérios de sucesso

| # | Critério (ROADMAP) | Evidência | Veredito |
|---|---|---|---|
| 1 | Ocupação ao vivo via WebSocket (sem refresh) | `api/routers/ws.py` polla `metricas_fluxo_zona` a cada 2 s e empurra JSON; `index.html` usa `new WebSocket('/ws')` com reconexão em 3 s; `test_ws_conecta_e_recebe_json` | PASS |
| 2 | Filtro de período no gráfico de séries | `app.js` monta `URLSearchParams` com `inicio`/`fim`/`granularidade` e chama `/metricas/series`; `test_index_tem_filtro_de_periodo` | PASS |
| 3 | Novo ambiente sobe com 1 comando | `docker-compose.yml` sobe postgres:16 + api com `docker-compose up`; schema aplicado via `initdb.d`; `test_compose_sobe_postgres_e_api` | PASS |
| 4 | Indicador de frescor — nunca dado velho como ao vivo | Cards mostram "há Xs"; `setInterval` marca classe `stale` + "⚠ Dados desatualizados" se > 10 s sem update; `test_ws_indicado_no_dashboard` | PASS |

## Invariantes de privacidade

| Invariante | Verificação | Veredito |
|---|---|---|
| Zero dado por-pessoa no payload WS | `test_ws_sem_campos_vetados` — grepa track_id/session_id/embedding/id_rastreio_local | PASS |
| Dashboard não expõe logs_acesso_api | `test_logs_nao_expostos_por_rota` (herdado Fase 4) + nenhuma rota nova lê a tabela | PASS |

## Resultado dos testes

```
62 passed, 18 skipped
```

Skips: testes que requerem `DB_TESTE=1` (PostgreSQL de teste) — corretos para CI sem banco.

## Decisões confirmadas nesta fase

| Decisão | Efeito |
|---|---|
| HTML+JS servido pela API | Zero Node/npm, mesmo processo uvicorn, deploy simples |
| Chart.js via CDN | Sem build, carregado em `cdn.jsdelivr.net/npm/chart.js` |
| WS polla o banco a cada 2 s | Isolamento do hot-loop mantido; sem event-driven (upgrade na Fase 7) |
| STALE após 10 s | Critério 4 do ROADMAP satisfeito por CSS + setInterval |
