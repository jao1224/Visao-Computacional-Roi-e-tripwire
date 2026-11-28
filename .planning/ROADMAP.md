# Roadmap: Visão Computacional para Hotelaria (Analytics de Fluxo)

## Overview

O sistema nasce do detector existente (`main.py`, YOLO CrowdHuman) e evolui em 9 fases verticais: primeiro uma fatia single-câmera que prova que a **ocupação por área está correta** (captura → detecção → ByteTrack efêmero → ocupação por ROI), depois a camada de produto (PostgreSQL com fila em lote → FastAPI → dashboard), em seguida a escala (multi-câmera RTSP com reconexão), a profundidade de analytics (dwell + heatmap de densidade agregado) e, por fim, validação de qualidade e a auditoria formal de LGPD (RIPD/LIA/ROPA, encarregado, plano de incidente) como gate antes de produção. Invariante em todas as fases: **saída exclusivamente agregada — zero tracking entre câmeras, zero frames em disco, zero dado por-pessoa** (LGPD art. 12 §2º). Invariante adicional: **nenhum stream real com hóspedes é ligado antes do gate da Fase 9** — fases 1–8 rodam exclusivamente com webcam, vídeos-amostra e MediaMTX local (sem titulares reais de hotel em tratamento).

## Phases

**Phase Numbering:**
- Integer phases (1, 2, 3): planned milestone work
- Decimal phases (2.1, 2.2): urgent insertions (marked with INSERTED)

- [x] **Phase 1: Fatia vertical single-câmera (captura, detecção, rastreio efêmero)** - Webcam/vídeo-amostra → YOLO corpo → ByteTrack em RAM com overlay, sem nada em disco (completed 2026-10-08)
- [x] **Phase 2: Contagem por zona e ocupação em tempo real** - Ocupação instantânea por zona ROI via interseção de área, com clamp/reset/reconciliação (overlay) (completed 2026-10-12)
- [x] **Phase 3: Persistência PostgreSQL (fila + escrita em lote)** - Schema só com configuração e métricas agregadas; I/O de banco fora do loop de vídeo
- [x] **Phase 4: API FastAPI de métricas e conformidade Marco Civil** - Endpoints somente-leitura, TTL de retenção e logs de acesso de 6 meses
- [x] **Phase 5: Dashboard web de ocupação e séries** - Ocupação ao vivo (WebSocket), séries com filtro de período e ambiente reproduzível (docker-compose)
- [x] **Phase 6: Multi-câmera e ingestão RTSP** - Múltiplos streams simultâneos com reconexão, watchdog e reconexão sem corromper contagens (completed 2026-11-28)
- [ ] **Phase 6.5: Interface de administração de câmeras e zonas** - Mural de snapshots em RAM, demarcação de ROI pela web e CRUD de câmeras (3 planos prontos, não iniciada)
- [ ] **Phase 7: Analytics de permanência e heatmap agregado** - Dwell por zona (ROI) e heatmap de densidade agregado exibidos no dashboard
- [ ] **Phase 8: Validação de qualidade e testes automatizados** - Suíte de testes das regras críticas e acurácia contra marcação manual em pico
- [ ] **Phase 9: Conformidade LGPD e preparação para produção** - Auditoria de código, RIPD/LIA/ROPA, aviso/encarregado e plano de resposta a incidente

## Phase Details

### Phase 1: Fatia vertical single-câmera (captura, detecção, rastreio efêmero)

**Goal**: Usuário tem o pipeline mínimo de visão funcionando em 1 câmera (webcam ou vídeo-amostra) — detecção de corpo + rastreio efêmero em RAM — com a base de privacidade (nada em disco) estabelecida desde o início
**Depends on**: Nothing (first phase)
**Requirements**: ING-01, ING-03, CNT-01, CNT-03
**Success Criteria** (what must be TRUE):
  1. Usuário processa webcam e arquivos de vídeo-amostra e vê caixas de corpo em tempo real na tela (overlay), sem qualquer detecção de face
  2. Rodar o pipeline não cria nenhum arquivo de imagem/frame/crop em disco (verificável por inspeção de diretórios antes/depois)
  3. IDs de rastreamento existem apenas enquanto a pessoa está no quadro — nada de ID, trilha ou log por-pessoa é gravado em arquivo ou banco
  4. Nenhum módulo ou dependência de face/biometria/demografia existe no código (busca no repositório vem vazia)

**Plans:** 4/4 plans complete
Plans:
**Wave 1**
- [x] 01-01-PLAN.md — Fundação: requirements + captura.py (fonte + capture_ts) + overlay.py + harness pytest
- [x] 01-02-PLAN.md — Rastreio efêmero: rastreio.py (YOLO + ByteTrack explícito, só corpo, guard boxes.id)

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 01-03-PLAN.md — Integração: main.py como ponto de entrada único (webcam/arquivo por CLI)

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 01-04-PLAN.md — Auditoria automatizada de privacidade (nada em disco, sem face) + verificação visual

### Phase 2: Ocupação e contagem por zona em tempo real (ROI-only)

**Goal**: Usuário obtém ocupação instantânea e contagem corretas por zona delimitada (ROI) — respondendo à incerteza real do projeto ("a ocupação por área está certa?") visualmente no overlay via presença e interseção de área ($\text{Área}(\text{Objeto}) \cap \text{Área}(\text{ROI})$), antes de qualquer banco ou dashboard. Tripwire desativado no momento.
**Depends on**: Phase 1
**Requirements**: CNT-02, CNT-04
**Success Criteria** (what must be TRUE):
  1. Usuário vê a área delimitada da zona (ROI) com a ocupação instantânea calculada por presença dentro do polígono e destacada via interseção de área no overlay
  2. Ocupação instantânea por zona é recalculada em tempo real a cada frame (contagem e percentual de área ocupada) e estabilizada sem dupla contagem espúria
  3. Reiniciar a fonte de vídeo (parar/retomar) não corrompe a ocupação: valores reconciliados, com reset/clamp de capacidade aplicados
  4. Sob rajada de detecções (flicker de caixa), a métrica de ocupação mantém-se estável e coerente com a presença real dentro do ROI

**Plans:** 4/4 plans complete
Plans:
**Wave 1**
- [x] 02-01-PLAN.md — Fundação: scaffold de testes (13 RED) + config/zonas.yaml + zona.py (constantes, helpers, carregar_zonas)

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 02-02-PLAN.md — Travessia: verificar_tripwires bidirecional (transição de lado + debounce + histerese) + podar_track_states — **funcionalidade desativada depois; o código permanece comentado**

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 02-03-PLAN.md — Ocupação e reconciliação: atualizar_ocupacao (recontagem + clamp [0, capacidade] + resets) + reconciliar_fonte

**Wave 4** *(blocked on Wave 3 completion)*
- [x] 02-04-PLAN.md — Integração visual: overlay (ROIs/cards + interseção) + main.py wiring + auditoria de privacidade + checkpoint humano

> 📌 **Nota de escopo (2026-10-21):** a Fase 2 entregou **ocupação por área (ROI)** com interseção `Área(Objeto) ∩ Área(ROI)`. O tripwire bidirecional previsto no Wave 2 foi **desativado por decisão do usuário** — o código está comentado (não removido) em `zona.py`, `overlay.py` e `main.py`. A recontagem por frame é o mecanismo vigente de contagem/ocupação.

### Phase 3: Persistência PostgreSQL (fila + escrita em lote)

**Goal**: Eventos agregados ganham verdade durável no PostgreSQL sem nunca tocar o loop de vídeo — fila em memória + batch writer idempotente, schema apenas de configuração e métricas agregadas
**Depends on**: Phase 2
**Requirements**: API-01, QUA-01
**Success Criteria** (what must be TRUE):
  1. Eventos de contagem chegam ao PostgreSQL via fila em lote (size-or-time), e nenhuma operação de banco acontece dentro do loop de vídeo (verificável por código/review e métrica de FPS)
  2. O banco contém apenas tabelas de configuração (câmeras, zonas) e métricas agregadas — nenhuma tabela ou coluna por-pessoa (sessões, traces, rotas) existe no schema; apenas métricas por janela (zona/câmera e célula da grade) são gravadas, sem `track_id`, `session_id` ou qualquer chave individual
  3. Latência do loop permanece ≤ 5 ms/frame em GPU mesmo com o escritor ativo
  4. Reentregar um lote após interrupção não duplica contagens (idempotência via evento UUID)

**Plans:** 2/2 plans complete
Plans:
**Wave 1**
- [x] 03-01-PLAN.md — Schema restrito (cameras/zonas + métricas agregadas, heatmap por célula, dwell) + config de conexão + testes de privacidade
**Wave 2**
- [x] 03-02-PLAN.md — Fila em memória + agregador por janela + batch writer idempotente + integração no pipeline + testes de isolamento/privacidade

### Phase 4: API FastAPI de métricas e conformidade Marco Civil

**Goal**: Consumidores (dashboard, futuros integrantes) consultam métricas somente-leitura via API, com retenção documentada e logs de acesso conforme o Marco Civil
**Depends on**: Phase 3
**Requirements**: API-02, API-03, API-04
**Success Criteria** (what must be TRUE):
  1. Cliente consulta endpoints somente-leitura de contagem, ocupação, séries temporais, histogramas e heatmap agregado e recebe JSON válido
  2. TTL de retenção está documentado por tipo de métrica e aplicado de fato (registro antigo some após o prazo)
  3. Cada acesso à API gera log com IP/data/hora/ação (mínimo funcional) e logs são retidos exatamente 6 meses, sob sigilo
  4. Nenhum endpoint da API expõe dado por-pessoa (auditando rotas e respostas)

**Plans**: 3 completed

**Wave 1**
- [x] 04-01-PLAN.md — Fundação: dependências, tabela logs_acesso_api, app FastAPI + middleware de acesso

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 04-02-PLAN.md — 5 endpoints somente-leitura de métricas + schemas Pydantic + auditoria negativa
- [x] 04-03-PLAN.md — config/ttl.yaml + scripts/purge_ttl.py (90d métricas, 180d logs) + testes

### Phase 5: Dashboard web de ocupação e séries

**Goal**: Gestão do hotel vê ocupação ao vivo e tendências no navegador, com ambiente reproduzível de ponta a ponta
**Depends on**: Phase 4
**Requirements**: DSH-01, DSH-02, OPS-02
**Success Criteria** (what must be TRUE):
  1. Usuário abre o dashboard e vê a ocupação instantânea por zona atualizando em tempo real via WebSocket (sem refresh)
  2. Usuário filtra séries temporais de contagem/ocupação por período e vê o gráfico responder
  3. Novo ambiente sobe com um comando (docker-compose: PostgreSQL + API + dashboard) e o sistema funciona de ponta a ponta
  4. Dashboard indica frescor/health da métrica (o usuário nunca confere dado velho como se fosse ao vivo)

**Plans**: 3 completed

**Wave 1**
- [x] 05-01-PLAN.md — WebSocket /ws (polla banco, empurra JSON) + dashboard HTML com cards ao vivo e indicador de frescor

**Wave 2** *(blocked on Wave 1 completion)*
- [x] 05-02-PLAN.md — Séries temporais com filtro de período + histograma (Chart.js via CDN)

**Wave 3** *(blocked on Wave 2 completion)*
- [x] 05-03-PLAN.md — Dockerfile + docker-compose (PostgreSQL + API) + .env.example

### Phase 6: Multi-câmera e ingestão RTSP

**Goal**: Sistema processa múltiplos streams simultâneos com a robustez de produção (reconexão, watchdog) sem corromper contagens — exercitado via MediaMTX/amostras antes de os DVRs reais chegarem
**Depends on**: Phase 5
**Requirements**: ING-02, OPS-01
**Success Criteria** (what must be TRUE):
  1. Sistema processa múltiplas câmeras RTSP simultaneamente (fonte local MediaMTX/vídeos-amostra) com tracker por câmera
  2. Derrubar um stream e reconectá-lo (teste de cable-pull) não corrompe contagens: sessões fechadas, ocupação reconciliada, tracker resetado
  3. Stream que trava é detectado pelo watchdog (staleness) e reconectado com backoff exponencial, sem intervenção manual
  4. Com N câmeras, a latência/frescor por câmera permanece dentro do orçamento (benchmark no hardware real documentado)

**Plans**: 1 completed

**Wave 1**
- [x] 06-01-PLAN.md — Multi-câmera (índice/arquivo/RTSP), watchdog com backoff, reconciliação na queda e benchmark com MediaMTX local

### Phase 6.5: Interface de administração de câmeras e zonas (INSERTED 2026-11-27)

**Goal**: Operador gerencia câmeras e zonas pelo navegador — mural de snapshots de todas as câmeras, demarcação de zonas por clique sobre o frame, edição de polígonos e CRUD de câmeras — substituindo o fluxo desktop (demarcar_zona.py) por UI web
**Depends on**: Phase 6
**Requirements**: OPS-04
**Success Criteria** (what must be TRUE):
  1. Operador vê o mural /admin/cameras com um card por câmera mostrando snapshot JPEG atualizado a cada 2 s, nome, localização e status (online/offline)
  2. Operador clica numa câmera, abre o frame ampliado e demarca zona desenhando polígono com cliques — zona salva no banco e no YAML, imediatamente contada pelo pipeline
  3. Operador edita/exclui zonas existentes (mover vértices, alterar capacidade) com feedback visual imediato sobre o snapshot
  4. A demarcação por UI gera exatamente o mesmo resultado do demarcar_zona.py (YAML + banco compatíveis, sem duplicação de fonte de verdade)
  5. Acesso restrito: /admin protegido por token via env (proteção mínima para rede interna, alinhada à Fase 9)
  6. Snapshots JPEG são servidos pela API diretamente do frame capturado pelo pipeline — zero vídeo completo na rede, zero frame em disco (LGPD por design)

**Plans**: 0/3 plans complete

### Phase 7: Analytics de permanência e heatmap agregado

**Goal**: Usuário enxerga quanto tempo as pessoas permanecem em cada zona e onde o fluxo se concentra — sempre como agregados, nunca como traço por pessoa
**Depends on**: Phase 6
**Requirements**: DWL-01, DWL-02, DSH-03
**Success Criteria** (what must be TRUE):
  1. Dwell time por zona é calculado em RAM com timeout de saída e fechamento de sessões zumbis; no banco persistem somente histograma/soma/n por zona×janela — nenhuma linha por pessoa
  2. Heatmap de densidade agregado (célula × janela de tempo) é gerado por câmera/zona a partir de posições efêmeras, sem qualquer histórico por-pessoa
  3. Usuário vê no dashboard o heatmap de densidade e o histograma de permanências
  4. Auditoria do schema confirma que dwell e heatmap não gravaram nenhum identificador individual

**Plans**: TBD
**UI hint**: yes

### Phase 8: Validação de qualidade e testes automatizados

**Goal**: Regras críticas do sistema cobertas por testes automatizados e acurácia da contagem medida contra marcação manual em condições de pico (webcam/amostra)
**Depends on**: Phase 7
**Requirements**: QUA-02, QUA-03
**Success Criteria** (what must be TRUE):
  1. Suíte de testes automatizados cobre ocupação por área/interseção, dwell+timeout, fila e reconexão — e passa de ponta a ponta com um comando
  2. Contagem validada contra marcação manual em vídeo de pico (webcam/amostra), com relatório de acurácia (erro médio + faixa) documentado
  3. Definição escrita de "quem conta" (ex.: exclui equipe?) é aplicada na validação e registrada no relatório

**Plans**: TBD

### Phase 9: Conformidade LGPD e preparação para produção

**Goal**: Auditoria formal de LGPD aprovada e documentação de compliance (RIPD/LIA/ROPA, encarregado, plano de incidente) prontas — gate antes de qualquer implantação real
**Depends on**: Phase 8
**Requirements**: PRV-01, PRV-02, PRV-03, PRV-04, PRV-05, OPS-03
**Success Criteria** (what must be TRUE):
  1. Auditoria de código automatizada roda e passa: nada por-pessoa é gravado (busca por track_id/session_id persistido, trilha, rota, embedding), nenhum frame em disco, nenhum módulo de face/biometria
  2. RIPD + LIA (interesse legítimo, art. 10 §3) + registro de operações (art. 37) existem como documentos revisados, anteriores a produção
  3. Aviso de monitoramento está afixado nas áreas monitoradas e encarregado indicado com contato publicado (art. 41, Res. ANPD 18/2024)
  4. Plano de resposta a incidente de segurança documentado, incluindo comunicação à ANPD e titulares (art. 48)

**Plans**: TBD

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9

| Phase | Status | Completion Date |
|-------|--------|-----------------|
| 01 | ✅ Complete | 2026-10-08 |
| 02 | ✅ Complete | 2026-10-12 |
| 03 | ✅ Complete | 2026-10-21 |
| 04 | ✅ Complete | 2026-11-27 |
| 05 | ✅ Complete | 2026-11-27 |
| 06 | ✅ Complete | 2026-11-28 |
| 07 | ⏳ Pending | — |
| 08 | ⏳ Pending | — |
| 09 | ⏳ Pending | — |

**Posição atual (2026-11-28):** 6/9 fases concluídas (67%) · 16/28 requisitos concluídos · 115 testes verdes com PostgreSQL (`DB_TESTE=1 ... pytest tests/ -q`) · próxima fase: **Phase 6.5 — Interface de administração de câmeras e zonas**.

---

## Planning Seeds (Ideias Dormentes para Futuras Fases)

Ideias validadas, documentadas mas não em roadmap imediato — aguardando trigger de implementação:

### SEED-261014-szc: Mapa de ocupação por área (Heatmap de Densidade)

- **Plantado em:** 2026-10-14
- **Status:** Dormant
- **Trigger:** Ao planejar Fase 7 (Analytics de permanência e heatmap agregado — requisito `DWL-02`)
- **Escopo:** Implementação da fórmula $\text{Interseção} = \text{Área}(\text{Objeto}) \cap \text{Área}(\text{ROI})$ em grade rasterizada (células ocupadas acumuladas no tempo)
- **Localização:** `.planning/seeds/SEED-261014-szc-mapa-de-ocupacao-por-area.md`
- **Motivo:** A Fase 2 usa apenas ponto do pé para ocupação instantânea; para heatmap agregado (Fase 7) precisamos rastrear área/silhueta inteira

### SEED-261015-demarcador-zonas-roi: Demarcador Interativo de Zonas ROI por Clique

- **Plantado em:** 2026-10-15
- **Status:** Dormant (mas com MVP implementado em `demarcar_zona.py`)
- **Trigger:** Preparação para Fase 5 (Dashboard CRUD de zonas com interface gráfica)
- **Escopo:** Utilitário local (não faz parte do pipeline de produção) com interface OpenCV para demarcar polígonos de ROI por clique, edição de pontos, alinhamento automático (`a`), retângulo perfeito (`r`), desfazer (`u`)
- **Localização:** `.planning/seeds/SEED-261015-demarcador-zonas-roi.md` e `demarcar_zona.py`
- **Motivo:** Eliminar edição manual de coordenadas em YAML; preparar base para futuro dashboard interativo
