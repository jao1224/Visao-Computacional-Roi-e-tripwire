# Phase 4 — Verificação (goal-backward)

**Data:** 2026-11-27
**Branch:** implementacao-do-banco-de-dados
**Método:** cada critério de sucesso do ROADMAP confrontado com evidência no código e testes.

## Critérios de sucesso

| # | Critério (ROADMAP) | Evidência | Veredito |
|---|---|---|---|
| 1 | 5 endpoints somente-leitura (contagem, ocupação, séries, histograma, heatmap agregado) com JSON válido | `api/routers/metricas.py`: `/ocupacao`, `/series`, `/histograma`, `/heatmap`, `/dwell`; `api/routers/configuracao.py`: `/cameras`, `/zonas`; todos com `response_model` em `api/schemas.py`; `test_heatmap_e_dwell_retornam_json_valido`, `test_heatmap_e_dwell_leem_agregados_e_respeitam_periodo`, `test_writer_grava_heatmap_e_dwell_no_banco_e_api_le` | PASS |
| 2 | TTL documentado e aplicado por tipo de métrica | `config/ttl.yaml`: 90 dias para `metricas_fluxo_zona`, `heatmap_densidade_camada`, `dwell_agregado_zona`; 180 dias para logs; `scripts/purge_ttl.py` lê o YAML, remove em lotes e é agendável; `test_purge_remove_antigos_e_preserva_recentes`, `test_purge_idempotente`, `test_dry_run_nao_remove` | PASS |
| 3 | Log de acesso com IP/data/hora/ação, retido 6 meses, sob sigilo | `api/middleware.py` registra `ip`, `metodo`, `caminho`, `status_http` (com `data_hora DEFAULT NOW()`) em `logs_acesso_api`; `test_log_gerado_por_request` confirma o registro; `test_logs_retenidos_ate_180_dias` confirma 100 dias preservados e 200 removidos; `test_logs_nao_expostos_por_rota` proíbe rota de log | PASS |
| 4 | Nenhum endpoint expõe dado por-pessoa | `_sem_campos_vetados` varre as 8 rotas HTTP em `test_auditoria_campos_vetados_em_todas_rotas`; SQL de todas as rotas lê apenas `metricas_fluxo_zona`, `cameras`, `zonas`, `heatmap_densidade_camada`, `dwell_agregado_zona`; `test_ws_sem_campos_vetados` cobre o WebSocket | PASS |

## Invariantes conferidos

| Invariante | Evidência | Veredito |
|---|---|---|
| Documentação interativa (plano mestre) | FastAPI expõe `/docs` e `/openapi.json`; o spec lista as 8 rotas HTTP, inclusive heatmap e dwell | PASS |
| Somente GET/WS (nenhuma escrita pela API) | `@router.get` em todos os endpoints de `api/routers` | PASS |
| Purge nunca apaga log com menos de 180 dias | `test_logs_retenidos_ate_180_dias` | PASS |
| Falha ao gravar log não derruba a resposta | `_registrar_acesso` captura exceção e avisa no stderr | PASS |
| Campos vetados ausentes também em heatmap/dwell | `test_heatmap_e_dwell_retornam_json_valido` e auditoria geral | PASS |

## Pendências encontradas e corrigidas

1. O plano `04-02` e o critério 1 do ROADMAP exigiam 5 endpoints de métricas, mas o código tinha apenas 3. Foram adicionados `/metricas/heatmap` e `/metricas/dwell`, ambos sobre tabelas agregadas já presentes no schema da Fase 3, com filtros de câmera/zona e período, `response_model` Pydantic e testes de dados reais. Commit `4ef9db8`.
2. As tabelas de heatmap e dwell ainda não eram alimentadas, então os endpoints só devolviam lista vazia. `persistencia/agregador.py` passou a contar detecções por célula e permanências efêmeras por zona; `persistencia/batch_writer.py` grava os dois agregados; `main.py` alimenta o agregador sem SQL no hot-loop. Commits `0fb9bf9`.

**Validação ao vivo:** pipeline com vídeo-amostra e janela de 8 s gravou 39 células de heatmap e 3 janelas de dwell; `/metricas/heatmap` e `/metricas/dwell` devolveram os agregados com `camera_id`/`zona_id`, sem campo por-pessoa. Repetida após o ajuste de track sumido (`6a4873e`): 3 janelas novas de métricas, 39 células e 3 janelas de dwell. Varredura final: 10 rotas HTTP em 200 (inclusive `/docs` e `/openapi.json`), nenhum campo vetado em suas respostas, payload do `/ws` sem identificadores, 1 log por request, `purge(dry_run=True)` com os TTLs 90/90/90/180 lidos do YAML.

## Resultado dos testes

```
DB_TESTE=1 ... pytest tests/ -q   -> 106 passed
sem banco ... pytest tests/ -q    -> 82 passed, 24 skipped
```

Os skips sem banco são testes que exigem `DB_TESTE=1`. Aviso cosmético único: `StarletteDeprecationWarning` sobre `httpx` no `TestClient`.

## Decisões confirmadas nesta fase

| Decisão | Efeito |
|---|---|
| API somente-leitura | Nenhuma rota de escrita; ingestão continua no pipeline |
| Log de acesso no banco, nunca em rota | Cumpre Marco Civil art. 15 sem expor metadados |
| TTL de 90 dias para agregados, 180 para logs | Decisão de negócio registrada em YAML, aplicada por cron |
| Heatmap/dwell agregados expostos, não individuais | Tabela por célula/janela e por zona/janela; contagem e duração saem do agregador, o ID do ByteTrack fica só em RAM |
| Purge em lotes de 1000 | Evita transação longa em produção |

## Commits desta fase (mais recentes)

- `0fb9bf9` — heatmap e dwell agregados gravados pelo pipeline
- `8402426` — correção de documentação pendente
- `4ef9db8` — endpoints de heatmap e dwell agregados
- versão anterior da fase: fundação FastAPI, middleware de log, endpoints de métricas, config de TTL e purge
