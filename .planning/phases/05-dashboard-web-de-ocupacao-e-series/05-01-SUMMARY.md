# 05-01 — WebSocket de ocupação ao vivo + dashboard HTML

**Status:** implementado
**Data:** 2026-11-27

## Entregas
- `api/routers/ws.py` — endpoint `/ws` que polla `metricas_fluxo_zona` a cada 2 s e empurra JSON por zona (zona_id, codigo_zona, nome, ocupacao_media, pct_area_media, janela_fim)
- `api/dashboard/index.html` — dashboard servido em `/dashboard`: cards por zona, indicador de frescor ("há Xs", STALE em vermelho se > 10 s), reconexão WebSocket em 3 s
- `api/main.py` — registra router WS e monta StaticFiles em `/dashboard`
- `tests/test_ws_ocupacao.py` — payload WebSocket estruturado, sem campos vetados, dashboard serve HTML, HTML conecta no /ws

## Desvios do plano
- Nenhum. Falha de banco no poll envia lista vazia (cliente marca STALE) em vez de derrubar a conexão.

## Verificação
- 52 passed, 18 skipped (base anterior + 4 novos do WS/dashboard, quando DB_TESTE=1)
