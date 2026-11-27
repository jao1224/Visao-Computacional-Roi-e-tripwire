# Phase 4: API FastAPI de métricas e conformidade Marco Civil — Contexto

**Goal:** Consumidores (dashboard da Fase 5, futuros integrantes) consultam métricas somente-leitura via HTTP, com logs de acesso retidos 180 dias conforme o Marco Civil (art. 15) e TTL aplicado de fato.

**Depends on:** Phase 3 (concluída — schema `cameras`, `zonas`, `metricas_fluxo_zona`, `heatmap_densidade_camada`, `dwell_agregado_zona`)
**Requirements:** API-02, API-03, API-04

## Decisões-chave (vinculantes)

- **Somente-leitura:** Nenhum endpoint de escrita nesta fase. GET apenas.
- **Zero dado por-pessoa:** Herdado da Fase 3 — o banco só tem agregados, nenhum endpoint consegue expor o que não existe. Auditoria vira teste negativo (grep de `track_id`, `session_id`, `embedding` nas respostas).
- **Logs em banco, não em arquivo:** Tabela `logs_acesso_api` (ip, data_hora, metodo, rota, status_http) torna a retenção verificável por SQL. Nenhuma rota a expõe (sigilo — Marco Civil art. 15).
- **SQL direto, sem ORM:** psycopg2, queries agregadas no banco (`date_trunc` + GROUP BY), conexão reaproveitada de `db/config.py`.

## Decisões confirmadas com o usuário (2026-11-27)

| Tema | Decisão | Efeito no código |
|---|---|---|
| TTL das métricas (fluxo, heatmap, dwell) | **90 dias** | `config/ttl.yaml` + purge diário |
| Retenção dos logs de acesso | **180 dias fixos** (não meses de calendário) | `DELETE ... WHERE data_hora < NOW() - 180 days` |
| Mecanismo de purge | **Job Python + cron do sistema** | `scripts/purge_ttl.py`; `pg_cron` documentado como upgrade de produção |
| Granularidades de série | minute/hour/day via query param | `date_trunc` validado por regex |

## Por que essas escolhas

- **FastAPI 0.115 + Pydantic 2:** schemas de resposta garantem contrato e validam a ausência de campos vetados nos testes.
- **Middleware síncrono de log:** gravar após `call_next` captura o status real; falha no log não derruba o request (shortcut aceito para dashboard interno).
- **TTL no YAML, não hardcoded:** decisão de negócio registrada e alterável sem tocar código.

## Fora de escopo (nesta fase)

- Dashboard/WebSocket (Fase 5)
- Autenticação de API (a API roda em rede interna; revisar na Fase 9)
- `pg_cron` (upgrade de produção)

## Ver: 04-RESEARCH.md (stack verificada, padrões de middleware e purge)
