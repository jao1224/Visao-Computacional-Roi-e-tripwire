# Phase 5: Dashboard web de ocupação e séries — Contexto

**Goal:** Gestão do hotel vê ocupação ao vivo e tendências no navegador, com ambiente reproduzível de ponta a ponta (docker-compose: PostgreSQL + API + dashboard).

**Depends on:** Phase 4 (concluída — API FastAPI com endpoints de métricas)
**Requirements:** DSH-01, DSH-02, OPS-02

## Decisões confirmadas com o usuário (2026-11-27)

| Tema | Decisão | Efeito no código |
|---|---|---|
| Frontend | **HTML+JS servido pela própria API** | `api/dashboard/` com estáticos; sem Node, sem build; mesmo processo uvicorn serve tudo |
| Ocupação ao vivo | **WebSocket: API polla o banco e empurra** | Endpoint `/ws` na API que consulta `metricas_fluxo_zona` a cada 1-2 s e envia push aos clientes conectados |
| Gráficos | **Chart.js via CDN** | `<script src="cdn.jsdelivr.net/npm/chart.js>` no HTML; zero dependência de build |

## Decisões-chave (vinculantes)

- **Frescor visível:** todo card/gráfico ao vivo mostra "há Xs" (idade da última janela); se passar de N segundos sem atualização, marca "STALE" em vermelho — usuário nunca confere dado velho como ao vivo (critério 4 do ROADMAP).
- **Filtro de período:** séries com seletor início/fim + granularidade (minute/hour/day), chamando `/metricas/series` existente.
- **docker-compose:** `postgres` + `api` (Dockerfile do projeto) + dashboard é a própria API na porta 8000 — na prática 2 serviços.
- **Zero dado por-pessoa:** dashboard consome apenas os endpoints já auditados da Fase 4.
- **Idioma:** UI em português.

## Fora de escopo (nesta fase)

- Heatmap visual e dwell (Fase 7)
- Autenticação de usuário (rede interna; revisar na Fase 9)
- Multi-câmera (Fase 6)

## Ver: ROADMAP.md (critérios de sucesso 1-4)
