# Phase 5 — Verificação (goal-backward)

**Data:** 2026-11-27
**Branch:** implementacao-do-banco-de-dados
**Método:** cada critério de sucesso do ROADMAP confrontado com evidência no código, testes e execução ao vivo.

## Critérios de sucesso

| # | Critério (ROADMAP) | Evidência | Veredito |
|---|---|---|---|
| 1 | Ocupação ao vivo via WebSocket (sem refresh) | `api/routers/ws.py` publica a cada `INTERVALO_SEGUNDOS = 2`; `index.html` abre `/ws` com reconexão em 3 s e redesenha cards e gráficos ao fechar janela; `test_ws_conecta_e_recebe_json`, `test_graficos_atualizam_quando_fecha_janela` | PASS |
| 2 | Filtro de período no gráfico de séries | `app.js` centraliza `inicio`/`fim`/`granularidade` em `paramsPeriodo()` e reutiliza o filtro em `/metricas/series` e `/metricas/histograma`; série mostra média, pico (`MAX(ocupacao_maxima)`) e área em eixo próprio; `test_index_tem_filtro_de_periodo`, `test_histograma_usa_o_mesmo_filtro_da_serie`, `test_series_inclui_pico_por_periodo` | PASS |
| 3 | Novo ambiente sobe com um comando | `docker-compose.yml` sobe PostgreSQL 16 + API com schema via `initdb.d`; `test_dockerfile_existe`, `test_docker_compose_existe`, `test_compose_sobe_postgres_e_api` | PASS |
| 4 | Indicador de frescor — nunca dado velho como ao vivo | `STALE_DADOS_SEG = 120` calcula a idade da própria `janela_fim`; texto estável com timestamp e um único escritor; `test_index_stale_considera_idade_da_janela`, `test_frescor_tem_um_unico_escritor` | PASS |

## Invariantes de privacidade

| Invariante | Verificação | Veredito |
|---|---|---|
| Zero dado por-pessoa no payload WS | `test_ws_sem_campos_vetados` — grepa `track_id`/`session_id`/`embedding`/`id_rastreio_local` | PASS |
| Dashboard não expõe logs de acesso | `test_logs_nao_expostos_por_rota` (Fase 4) e nenhuma rota nova lê `logs_acesso_api` | PASS |
| Respostas de métricas sem campos vetados | `test_auditoria_campos_vetados_em_todas_rotas` e `_sem_campos_vetados` em todas as rotas de `/metricas` | PASS |

## Validação ao vivo

- Pipeline com webcam 640×480 e com vídeo 1280×720, janela de 60 s: janelas novas entraram no banco e série/histograma avançaram sem refresh (13 → 15 pontos; 52 → 54 janelas), sem erros JS.
- ROI demarcado na webcam é escalado pela resolução de referência: 59,6% do quadro na webcam contra 59,5% no vídeo.
- Botão de pico/área: ao abrir, só a média existe no gráfico; ao ligar, três séries; após recarga, volta a uma série.
- Dashboard servido em `http://localhost:8001/dashboard/`, `/health` e `/metricas/*` respondendo.

## Resultado dos testes

```
DB_TESTE=1 ... pytest tests/ -q   -> 99 passed
sem banco ... pytest tests/ -q    -> 78 passed, 21 skipped
```

Os skips sem banco são testes que exigem `DB_TESTE=1` — corretos para CI sem PostgreSQL.

## Decisões confirmadas nesta fase

| Decisão | Efeito |
|---|---|
| HTML+JS servido pela API | Zero Node/npm, mesmo processo uvicorn, deploy simples |
| Chart.js via CDN | Sem build, carregado em `cdn.jsdelivr.net/npm/chart.js` |
| WS polla o banco a cada 2 s | Isolamento do hot-loop mantido; sem event-driven (upgrade na Fase 7) |
| STALE após 120 s por idade da janela | Cobre a janela padrão de 60 s sem marcar dado recente como velho |
| Máxima é observada, não configurada | `ocupacao_maxima` vem da detecção por janela; capacidade é só metadado |
| Pico/área desligados por padrão | Os datasets só são criados quando o botão é ligado; sem depender do estado interno do Chart.js |
| Cache do painel desligado | `Cache-Control: no-store` em `/dashboard` e versão no `app.js`, para não servir JS antigo |

## Commits desta fase (mais recentes)

- `8ea23d9` — ocupação máxima por janela
- `cc48a6a` — gráficos ao vivo e filtro de período no histograma
- `fe1ef99` — escala do ROI pela resolução da fonte
- `f187f7e` — pico e área na série
- `b7d5661` — botão para mostrar pico e área
- `98076b1` — legenda limpa e sem cache do painel
- `63f3a7f` — séries extras só existem quando ligadas
