# Phase 4: API FastAPI de métricas e conformidade Marco Civil - Research

**Researched:** 2026-11-27
**Domain:** FastAPI read-only metrics API + access-log retention (Marco Civil art. 15) over PostgreSQL 16 (psycopg2, no ORM)
**Confidence:** HIGH

## Summary

A Fase 4 adiciona uma camada de API somente-leitura sobre as tabelas agregadas já criadas na Fase 3 (`cameras`, `zonas`, `metricas_fluxo_zona`, `heatmap_densidade_camada`, `dwell_agregado_zona`). Como todo dado na base já é agregado (o agregador da Fase 3 descarta valores por-pessoa antes de persistir), a API herda a garantia LGPD por construção: nenhum endpoint consegue expor dado por-pessoa porque nenhum existe. O trabalho de auditoria de rotas resume-se a (a) enumerar as rotas do app, (b) verificar que toda query SQL lê apenas as tabelas agregadas, e (c) testar negativamente que respostas não contêm identificadores (track_id, session_id, etc.).

O Marco Civil art. 15 exige que o provedor de aplicações mantenha "registros de acesso a aplicações de internet" — data/hora de uso + endereço IP de origem (definição do art. 5º, VIII) — sob sigilo, em ambiente controlado, por 6 meses [CITED: criminalplayer.com.br/lei/marco-civil/15] [CITED: jusbrasil.com Lei 12.965/2014 art. 5º VIII]. Isso mapeia diretamente para um middleware FastAPI que grava (IP, timestamp, método, rota, status) em tabela própria `logs_acesso_api`, com purge automático para exatamente 6 meses. O log em banco (não em arquivo) é a escolha certa: torna a retenção verificável por SQL e o "registro antigo some após o prazo" testável.

Para o purge/TTL, `pg_cron` é o padrão consolidado para deletes periódicos no PostgreSQL [CITED: freecodecamp.org — pg_cron scheduling], mas exige a extensão estar instalada e adicionada a `shared_preload_libraries`. Como o ambiente é local (PostgreSQL 16 em dev), e o TTL também se aplica às métricas, recomenda-se um job Python dedicado (`scripts/purge_ttl.py`) executável tanto via cron do sistema quanto manualmente, com `pg_cron` documentado como alternativa de produção. Isso mantém o projeto sem dependência de infraestrutura extra e torna o purge testável no CI com banco efêmero.

**Primary recommendation:** FastAPI 0.165 com APIRouter por recurso, dependência `get_conn()` (psycopg2 conn por request), middleware `@app.middleware("http")` gravando log de acesso em tabela, e job de purge Python com TTLs documentados (métricas 90 dias, logs de acesso 6 meses exatos).

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Servir métricas agregadas (JSON) | API / Backend | Database (agregação SQL) | Leitura direta via SQL; agregação adicional (séries, histogramas) feita no banco, formatação no endpoint |
| Log de acesso (IP/data/hora/ação) | API / Backend (middleware) | Database | Middleware captura por request; persistência em tabela para retenção controlada |
| Retenção/TTL (purge) | Database / job agendado | — | Delete periódico no banco; não é responsabilidade do request path |
| Garantia de zero dados por-pessoa | Database (schema) + API (auditoria) | Testes | A ausência nas tabelas é garantida pela Fase 3; a API audita rotas/respostas e testa negativamente |
| Documentação de TTL | Docs (README/docs/) | — | Documento textual por tipo de métrica |

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| fastapi | 0.165.0 | Framework da API | Padrão de facto Python; OpenAPI automático, validação Pydantic nativa [VERIFIED: pip index + Context7 /websites/fastapi_tiangolo] |
| uvicorn | 0.54.0 | Servidor ASGI | Servidor oficial recomendado pelo FastAPI [VERIFIED: pip index] |
| pydantic | 2.14.4 | Schemas de resposta/query | Já é dependência transitiva do FastAPI; usado para response_models e validação de query params [VERIFIED: pip index] |
| psycopg2-binary | >=2.9.9 | Driver PostgreSQL | Já instalado na Fase 3; conexão direta sem ORM conforme decisão do projeto |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| httpx | 0.29.0 | Cliente de teste (`TestClient` do FastAPI usa httpx) | Testes de endpoints [VERIFIED: pip index] |
| pytest / pytest-asyncio | 9.2.0 / 1.5.0 | Testes | Suite existente é pytest; endpoints síncronos com def não precisam de asyncio |
| pg_cron (extensão PG) | 1.x | Agendamento de purge no banco | Alternativa de produção ao job Python [CITED: freecodecamp.org] |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| psycopg2 + SQL direto | SQLAlchemy Core | Projeto decidiu sem ORM; SQL direto é suficiente para leitura de 5 endpoints |
| Middleware de log no banco | log de acesso em arquivo (access log uvicorn) | Arquivo não permite retenção exata de 6 meses verificável nem purge por SQL; banco sim |
| Job Python de purge | pg_cron | pg_cron é mais robusto em produção, mas exige configuração de servidor (`shared_preload_libraries`) — documentar como upgrade, usar job Python agora |
| APIRouter + schemas Pydantic | endpoints monolíticos no main.py | main.py já é o pipeline de vídeo; API separada em pacote `api/` evita acoplamento e importa OpenAPI limpo |

**Installation:**
```bash
pip install fastapi==0.165.0 uvicorn==0.54.0 httpx==0.29.0
# psycopg2-binary já presente (>=2.9.9); pydantic vem com fastapi
```

## Package Legitimacy Audit

| Package | Registry | Age | Downloads | Source Repo | slopcheck | Disposition |
|---------|----------|-----|-----------|-------------|-----------|-------------|
| fastapi | PyPI | ~9 anos | ~10M/mês (est.) | github.com/fastapi/fastapi | OK | Approved |
| uvicorn | PyPI | ~8 anos | alto | github.com/encode/uvicorn | OK | Approved |
| pydantic | PyPI | ~8 anos | muito alto | github.com/pydantic/pydantic | OK | Approved |
| httpx | PyPI | ~7 anos | alto | github.com/encode/httpx | OK | Approved |
| pytest | PyPI | ~20 anos | muito alto | github.com/pytest-dev/pytest | OK | Approved |
| pytest-asyncio | PyPI | ~8 anos | alto | github.com/pytest-dev/pytest-asyncio | OK | Approved |

**Packages removed due to slopcheck [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none

Versões confirmadas via `pip index versions` nesta sessão. Idade/downloads são estimativas de treinamento [ASSUMED] — verificado apenas que existem há anos e têm source repo oficial.

## Architecture Patterns

### System Architecture Diagram

```
Cliente HTTP (dashboard / futuro integrante)
        │  GET /api/v1/metricas/...  (somente leitura)
        ▼
┌─────────────────────────────────────────────┐
│ uvicorn → FastAPI app (api/app.py)           │
│  ┌───────────────────────────────────────┐   │
│  │ Middleware de log de acesso           │   │
│  │  captura IP, timestamp, método, rota  │   │
│  │  status → INSERT em logs_acesso_api   │───┼──► tabela logs_acesso_api
│  └───────────────────────────────────────┘   │        (TTL 6 meses exatos)
│  APIRouter /metricas → get_conn()            │
│  APIRouter /zonas    → get_conn()            │
│  APIRouter /cameras  → get_conn()            │
│  (dependência: psycopg2 conn por request)    │
└──────────────┬──────────────────────────────┘
               ▼  SELECT (somente leitura)
┌─────────────────────────────────────────────┐
│ PostgreSQL 16                               │
│  cameras, zonas                            │
│  metricas_fluxo_zona      (TTL 90 dias)     │
│  heatmap_densidade_camada (TTL 90 dias)      │
│  dwell_agregado_zona      (TTL 90 dias)      │
└──────────────┬──────────────────────────────┘
               ▲ DELETE ... WHERE criado_em < now() - interval
┌──────────────┴──────────────────────────────┐
│ scripts/purge_ttl.py (job agendado/diário)  │
│  TTLs documentados em config/ttl.yaml        │
└─────────────────────────────────────────────┘
```

### Recommended Project Structure

```
api/
├── __init__.py
├── app.py          # cria o FastAPI app, registra middleware + routers, lifespan abre pool
├── db.py           # get_conn() dependency (psycopg2), DSN de db/config.py
├── middleware.py   # log de acesso (IP, timestamp, método, rota, status)
├── schemas.py      # response_models Pydantic (todas agregadas)
└── routers/
    ├── __init__.py
    ├── metricas.py   # contagem, ocupação, séries, histograma
    ├── heatmap.py    # heatmap agregado
    ├── zonas.py      # metadados de zonas (id, nome, capacidade)
    └── cameras.py    # metadados de câmeras (sem RTSP URL na resposta)
db/
├── schema.sql       # + tabela logs_acesso_api (fase 4)
scripts/
└── purge_ttl.py     # job de retenção (métricas 90d, logs 180d)
config/
└── ttl.yaml         # TTLs documentados por tipo
tests/
├── test_api_endpoints.py      # happy path + JSON válido
├── test_api_privacidade.py    # auditoria: nenhuma rota expõe dado por-pessoa
├── test_log_acesso.py         # log gerado por acesso, retenção 6 meses
└── test_purge_ttl.py          # registro antigo some após o prazo
```

### Pattern 1: Dependência de conexão por request (sem ORM)

**What:** Um generator dependency que abre a conexão psycopg2 no início do request e fecha ao final.
**When to use:** Toda rota de leitura.
**Example:**
```python
# Source: padrão adaptado de fastapi.tiangolo.com/tutorial/dependencies/ + blog.danielclayton.co.uk
# api/db.py
from fastapi import Depends
import psycopg2
from db.config import get_dsn

def get_conn():
    conn = psycopg2.connect(get_dsn())
    try:
        yield conn
    finally:
        conn.close()

# api/routers/metricas.py
from fastapi import APIRouter, Depends
router = APIRouter(prefix="/api/v1", tags=["metricas"])

@router.get("/zonas/{zona_id}/ocupacao")
def ocupacao(zona_id: int, conn=Depends(get_conn)):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT janela_inicio, ocupacao_media, pct_area_media "
            "FROM metricas_fluxo_zona WHERE zona_id = %s ORDER BY janela_inicio DESC LIMIT 100",
            (zona_id,))
        rows = cur.fetchall()
    return [ {...} for r in rows ]
```
Projetado para leitura de baixo volume (dashboard interno); se escalar, trocar por pool (psycopg2.pool.SimpleConnectionPool) — `shortcut: sem pool, adequado para dashboard interno, upgrade quando houver concorrência real`.

### Pattern 2: Middleware de log de acesso (Marco Civil art. 15/5º-VIII)

**What:** `@app.middleware("http")` capturando IP, data/hora, método, rota e status, gravando em `logs_acesso_api`.
**When to use:** Todos os requests.
**Example:**
```python
# Source: https://fastapi.tiangolo.com/tutorial/middleware/ (adaptado)
# api/middleware.py
from datetime import datetime, timezone
from fastapi import Request
import psycopg2
from db.config import get_dsn

async def log_acesso(request: Request, call_next):
    response = await call_next(request)
    cliente_ip = request.client.host if request.client else None
    conn = psycopg2.connect(get_dsn())
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO logs_acesso_api (ip, data_hora, metodo, rota, status_code) "
                "VALUES (%s, %s, %s, %s, %s)",
                (cliente_ip, datetime.now(timezone.utc),
                 request.method, request.url.path, response.status_code))
        conn.commit()
    finally:
        conn.close()
    return response
```
Nota: capturar o IP após `call_next` garante o status real; gravar de forma síncrona é aceitável para dashboard interno. Sob sigilo: a tabela `logs_acesso_api` só é legível pelo dono do banco — nenhum endpoint a expõe.

### Pattern 3: Purge de retenção (TTL) com job Python

**What:** Script idempotente que deleta registros além do TTL, agendável via cron.
**Example:**
```python
# scripts/purge_ttl.py — Source: padrão freecodecamp.org pg_cron adaptado para job Python
import psycopg2
from datetime import datetime, timezone
from db.config import get_dsn

TTL = {
    "metricas_fluxo_zona":      "90 days",
    "heatmap_densidade_camada": "90 days",
    "dwell_agregado_zona":      "90 days",
    "logs_acesso_api":          "6 months",  # Marco Civil art. 15: exatamente 6 meses
}

def purge():
    conn = psycopg2.connect(get_dsn())
    with conn.cursor() as cur:
        for tabela, ttl in TTL.items():
            col = "data_hora" if tabela == "logs_acesso_api" else "criado_em"
            cur.execute(
                f"DELETE FROM {tabela} WHERE {col} < now() - interval %s",
                (f"{ttl}",))
            print(f"{tabela}: {cur.rowcount} registros removidos (TTL {ttl})")
    conn.commit()
    conn.close()

if __name__ == "__main__":
    purge()
```
Equivalente pg_cron (produção): `SELECT cron.schedule('purge-ttl', '0 3 * * *', $$SELECT purge_ttl()$$);` [CITED: freecodecamp.org/news/how-to-schedule-jobs-in-postgresql-with-pg_cron/]
`shortcut: interval '6 months' conta meses de calendário, não 180 dias exatos — se exigência for dias corridos, usar 180 days e documentar a escolha`

### Pattern 4: Auditoria de rotas (zero por-pessoa)

**What:** Teste que enumera todas as rotas do app e verifica aspas de resposta.
**Example:**
```python
# tests/test_api_privacidade.py
from fastapi.testclient import TestClient
from api.app import app

CAMPOS_VETADOS = ["track_id", "session_id", "id_rastreio", "pessoa", "rota", "jornada"]

def test_nenhuma_rota_expoe_dado_por_pessoa():
    with TestClient(app) as client:
        for route in app.routes:
            resp = client.get(route.path)  # rotas GET somente-leitura
            texto = resp.text.lower()
            for campo in CAMPOS_VETADOS:
                assert campo not in texto, f"rota {route.path} vazou '{campo}'"

def test_todas_rotas_somente_leitura():
    for route in app.routes:
        assert route.methods.issubset({"GET", "HEAD"}), \
            f"rota {route.path} não é somente-leitura"
```

### Anti-Patterns to Avoid
- **Log de acesso em arquivo rotacionado por logrotate:** não permite retenção exata de 6 meses auditável por SQL; retenção vira estimativa de tamanho de arquivo. Usar tabela.
- **Retenção "no máximo 6 meses" interpretada como "para sempre ok":** o art. 15 fixa 6 meses; guardar mais sem ordem judicial conflita com minimização LGPD. O purge DELETA além de 6 meses — log antigo some.
- **Expor `rtsp_url` no endpoint de câmeras:** é credencial de infraestrutura; omitir da resposta.
- **Query string no log:** IP+data/hora+ação bastam (art. 5º VIII); gravar query strings pode capturar dados pessoais desnecessários. Gravar apenas `path`.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Validação de query params / serialização JSON | parsing manual | Pydantic response_models + FastAPI | Gera OpenAPI, valida tipos, evita JSON inválido |
| Roteamento HTTP | if/elif por path | APIRouter | Prefixos, tags, dependências por router |
| Teste de HTTP | urllib manual | TestClient (httpx) | Requisito 1 pede "JSON válido" — TestClient valida resposta como cliente real |
| Agregação de séries temporais em Python | carregar tudo e agregar em RAM | `date_trunc` + GROUP BY no PostgreSQL | Menos memória, menos código |

**Key insight:** toda a lógica "difícil" (agregação, séries, histogramas) já está em SQL do banco; a API é uma camada fina de leitura. Resistir a adicionar cache, autenticação JWT ou versionamento além de `/api/v1` nesta fase — nenhum requisito os pede.

## Common Pitfalls

### Pitfall 1: Middleware abre conexão por request + por log = 2 conexões/request
**What goes wrong:** cada request abre a conexão de leitura (dependency) e o middleware abre outra para gravar log; em picos esgota conexões do PostgreSQL.
**Why it happens:** middleware e dependency têm ciclos de vida independentes.
**How to avoid:** está OK para dashboard interno (baixo volume); documentar limite. Se necessário, `psycopg2.pool.SimpleConnectionPool` compartilhado.
**Warning signs:** `FATAL: too many connections`.

### Pitfall 2: `datetime.now()` sem timezone
**What goes wrong:** timestamps ingênuos comparados com `TIMESTAMPTZ` do schema geram purge incorreto ou logs com hora local ambígua.
**Why it happens:** `datetime.now()` retorna naive; o schema usa `TIMESTAMP WITH TIME ZONE`.
**How to avoid:** sempre `datetime.now(timezone.utc)`; serializar em ISO 8601 com `Z`.
**Warning signs:** logs 3h deslocados; purge deletando registros novos.

### Pitfall 3: `interval '6 months'` ≠ 6 meses de dias corridos
**What goes wrong:** a retenção "6 meses" do Marco Civil interpretada como 6 meses de calendário pode significar 181-184 dias; um auditor pode exigir a definição.
**Why it happens:** PostgreSQL `interval` é semântico de calendário.
**How to avoid:** decidir e documentar em `config/ttl.yaml` (ex.: `180 days` explícito) — o requisito 3 pede "exatamente 6 meses", então escolher uma interpretação e registrá-la.
**Warning signs:** discussão de auditoria sobre o que "6 meses" significa.

### Pitfall 4: TestClient sem banco real → testes falsos-verdes
**What goes wrong:** endpoints que dependem de PostgreSQL testados com mocks retornam JSON válido mas o SQL real está errado.
**Why it happens:** mockar psycopg2 é frágil.
**How to avoid:** testes de integração contra PostgreSQL real (o projeto já depende dele localmente); usar banco efêmero ou transação com rollback por teste.
**Warning signs:** testes passam sem PostgreSQL rodando.

### Pitfall 5: Endpoint de heatmap retorna grade inteira (payload gigante)
**What goes wrong:** heatmap agregado por câmera/janela pode ter milhares de células; sem filtro de janela a resposta explode.
**How to avoid:** exigir `janela_inicio`/`janela_fim` como query params obrigatórios; paginar/limitar janelas por request.

### Pitfall 6: uvicorn rodando junto do pipeline de vídeo no main.py
**What goes wrong:** importar main.py na API puxa ultralytics/opencv, pesado e quebra o deploy isolado da API.
**How to avoid:** app da API em pacote `api/` separado; rodar com `uvicorn api.app:app`; o pipeline de vídeo continua sendo processo separado.

## Code Examples

### Endpoints por recurso (SQL direto, tudo somente-leitura)

```python
# Source: SQL sobre schema da Fase 3 (db/schema.sql) — verificado no codebase
# GET /api/v1/zonas — metadados
cur.execute("SELECT id, codigo_zona, nome, tipo_zona, capacidade_maxima FROM zonas ORDER BY id")

# GET /api/v1/zonas/{id}/contagem — contagem agregada por janela
cur.execute("""SELECT janela_inicio, janela_fim, ocupacao_media
              FROM metricas_fluxo_zona WHERE zona_id = %s
              AND janela_inicio >= %s ORDER BY janela_inicio""", (zona_id, desde))

# GET /api/v1/zonas/{id}/series?resolucao=hora — série temporal
cur.execute("""SELECT date_trunc(%s, janela_inicio) AS bucket,
                      avg(ocupacao_media) AS ocupacao
              FROM metricas_fluxo_zona WHERE zona_id = %s
              GROUP BY bucket ORDER BY bucket""", (resolucao, zona_id))

# GET /api/v1/zonas/{id}/histograma — histograma de dwell
cur.execute("""SELECT histograma FROM dwell_agregado_zona
              WHERE zona_id = %s ORDER BY janela_inicio DESC LIMIT 1""", (zona_id,))

# GET /api/v1/heatmap/cameras/{id}?janela_inicio=...&janela_fim=... — heatmap agregado
cur.execute("""SELECT grade_x, grade_y, contador FROM heatmap_densidade_camada
              WHERE camera_id = %s AND janela_inicio >= %s AND janela_fim <= %s""",
            (camera_id, inicio, fim))
```

### Schema da tabela de logs (adição à Fase 4)

```sql
-- logs_acesso_api — Marco Civil art. 15: data/hora + IP, sob sigilo, 6 meses
CREATE TABLE IF NOT EXISTS logs_acesso_api (
    id BIGSERIAL PRIMARY KEY,
    ip INET,
    data_hora TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metodo VARCHAR(10) NOT NULL,
    rota VARCHAR(255) NOT NULL,
    status_code INT
);
CREATE INDEX IF NOT EXISTS idx_logs_acesso_data ON logs_acesso_api(data_hora);
```
Nota: gravar apenas o `path` (não query string) — ver anti-patterns.

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `@app.on_event("startup")` | lifespan via `@asynccontextmanager` | FastAPI ~0.93+ | Se precisar de pool/eventos de ciclo, usar lifespan |
| `TestClient` sobre requests | TestClient sobre httpx | FastAPI 0.100+ | `httpx` é dependência de teste obrigatória |
| access log em arquivo | log estruturado em banco p/ retenção auditável | — | Requisito Marco Civil força retenção controlada, não infinita |

**Deprecated/outdated:**
- `@app.on_event`: depreciado, usar lifespan [CITED: fastapi.tiangolo.com/advanced/events]
- pydantic v1 `class Config`: usar `model_config` / `Field` (v2 já é o padrão com fastapi 0.165)

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | "6 meses" pode ser implementado como `interval '6 months'` (calendário) ou 180 dias — escolha documentável; recomendação: 180 dias explícitos | TTL / Purge | Auditoria pode discordar da interpretação; custo de trocar é uma linha |
| A2 | Dashboard interno = volume de requests baixo; conexão por request sem pool é suficiente | Patterns | Se houver concorrência real, adicionar SimpleConnectionPool |
| A3 | TTL de métricas agregadas: 90 dias sugerido (não especificado no requisito) | TTL / config | Usuário deve confirmar os TTLs por tipo de métrica em `config/ttl.yaml` |
| A4 | Idade/downloads dos pacotes na auditoria são estimativas de treinamento | Package Audit | Baixo — existência e versão foram verificadas via pip index nesta sessão |
| A5 | O hotel opera como "provedor de aplicações de internet" sujeito ao art. 15 (pessoa jurídica, atividade organizada com fins econômicos) | Marco Civil | Se não se aplicar, retenção de 6 meses é ainda assim uma boa prática documentada; interpretação jurídica é do usuário |
| A6 | API roda em processo separado do pipeline de vídeo (uvicorn api.app:app) | Structure | Se rodar embutido, import de ultralytics pesa o boot da API |

## Open Questions

1. **TTLs exatos por tipo de métrica**
   - What we know: logs de acesso = 6 meses (Marco Civil); métricas não têm prazo legal.
   - What's unclear: 30/90/180/365 dias para metricas_fluxo_zona, heatmap, dwell.
   - Recommendation: planner cria `config/ttl.yaml` com valores propostos (90d) e checkpoint de confirmação do usuário.

2. **"6 meses" = calendário ou 180 dias?**
   - What we know: PostgreSQL suporta ambos.
   - What's unclear: preferência do usuário/auditor.
   - Recommendation: 180 dias explícitos, documentado; trivial de mudar.

3. **pg_cron disponível no ambiente de produção?**
   - What we know: extensão existe no PG 16 mas requer `shared_preload_libraries`.
   - What's unclear: infra de produção do hotel.
   - Recommendation: job Python agora; pg_cron documentado como upgrade.

4. **Autenticação da API**
   - What we know: nenhum requisito pede auth; a API é interna e somente-leitura sem dado pessoal.
   - What's unclear: rede onde a API ficará exposta.
   - Recommendation: fora do escopo desta fase (requisitos são API-02/03/04); mencionar em deferred.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| PostgreSQL 16 | Fase 3 (base), Fase 4 (API lê) | ✓ (schema/seed existem e Fase 3 implementada) | 16 | — |
| Python | runtime | ✓ | 3.14.4 | — |
| psycopg2-binary | driver DB | ✓ (requirements.txt >=2.9.9) | >=2.9.9 | — |
| fastapi / uvicorn | API | ✗ (não instalados) | 0.165.0 / 0.54.0 | instalar no venv do projeto |
| httpx | TestClient | ✗ | 0.29.0 | instalar como dev-dependency |
| pg_cron | purge alternativo | ? (não verificado no servidor) | — | job Python com cron do sistema |
| venv do projeto (.venv) | execução | ✓ existe | — | — |

**Missing dependencies with no fallback:** none (instalação via pip no venv é o plano).
**Missing dependencies with fallback:** pg_cron → job Python agendado por cron do sistema.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (9.2.0) — suite já existe em `tests/` |
| Config file | nenhum dedicado; usar `pytest tests/` (fixtures em conftest.py se necessário) |
| Quick run command | `python -m pytest tests/ -x -q` |
| Full suite command | `python -m pytest tests/ -q` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| API-02 | Endpoints somente-leitura retornam JSON válido (contagem, ocupação, séries, histograma, heatmap) | integration | `python -m pytest tests/test_api_endpoints.py -x -q` | ❌ Wave 0 |
| API-03 | Log de acesso gerado com IP/data/hora/ação; retenção 6 meses aplicada (registro antigo some) | integration | `python -m pytest tests/test_log_acesso.py tests/test_purge_ttl.py -x -q` | ❌ Wave 0 |
| API-04 | Nenhuma rota expõe dado por-pessoa (auditoria de rotas e respostas) | unit + integration | `python -m pytest tests/test_api_privacidade.py -x -q` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `python -m pytest tests/ -x -q`
- **Per wave merge:** `python -m pytest tests/ -q`
- **Phase gate:** suite completa verde antes de `/gsd-verify-work`

### Wave 0 Gaps
- [ ] `tests/test_api_endpoints.py` — cobre API-02 (JSON válido, 200, shape)
- [ ] `tests/test_api_privacidade.py` — cobre API-04 (rotas GET-only, campos vetados ausentes)
- [ ] `tests/test_log_acesso.py` — cobre API-03 (um log por acesso, campos IP/data/hora/ação)
- [ ] `tests/test_purge_ttl.py` — cobre API-02/API-03 (registro antigo some após TTL; log de 6 meses some no dia 181)
- [ ] `tests/conftest.py` — fixture de banco efêmero/rollback + TestClient
- [ ] Instalação: `pip install fastapi==0.165.0 uvicorn==0.54.0 httpx==0.29.0` no venv

## Security Domain

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | no (nesta fase) | fora de escopo; API interna somente-leitura — documentar em deferred |
| V3 Session Management | no | sem sessões |
| V4 Access Control | partial | nenhum endpoint mutável; rotas auditadas como GET-only por teste |
| V5 Input Validation | yes | Pydantic nos query/path params (tipos, limites de janela) |
| V6 Cryptography | no | sem cripto própria; sigilo dos logs garantido por não-exposição (nenhuma rota lê logs_acesso_api) |
| V9 Logging | yes | middleware de acesso em tabela, TTL controlado |

### Known Threat Patterns for FastAPI + raw SQL

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|--------------------|
| SQL injection | Tampering | queries parametrizadas (%s) em TODO endpoint; nunca f-string com input |
| Exposição de credenciais (rtsp_url) | Information Disclosure | omitir rtsp_url do response_model de câmeras |
| Log de acesso virando dado pessoal desnecessário | Information Disclosure | gravar só path (não query string), IP + timestamp; sem user-agent |
| Acesso indevido à tabela de logs | Information Disclosure (sigilo art. 15) | nenhuma rota expõe logs_acesso_api; leitura só via psql pelo administrador |
| Enumeração de zonas inexistente → 404 vaza informação? | — | 404 simples sem detalhe; zone_id é INT sequencial, aceitável em API interna |

## Project Constraints (from AGENTS.md)

Nenhum `AGENTS.md` presente no repositório — verificado nesta sessão. Diretivas da Fase 3 (schema sem dados por-pessoa, SQL direto sem ORM) tratadas como decisões travadas do projeto.

## Sources

### Primary (HIGH confidence)
- Context7 `/websites/fastapi_tiangolo` — middleware, using-request-directly, APIRouter/include_router, bigger applications
- fastapi.tiangolo.com/tutorial/middleware/ — padrão de middleware @app.middleware("http")
- Codebase: db/schema.sql (tabelas e colunas reais), db/config.py (get_dsn), persistencia/agregador.py, .planning/phases/03-*/03-CONTEXT.md

### Secondary (MEDIUM confidence)
- blog.danielclayton.co.uk/posts/database-connections-with-fastapi — padrão conn-per-request vs pool
- freecodecamp.org/news/how-to-schedule-jobs-in-postgresql-with-pg_cron/ — pg_cron scheduled delete pattern
- criminalplayer.com.br/lei/marco-civil/15 — texto do art. 15 (retenção 6 meses, sob sigilo)
- jusbrasil.com — Lei 12.965/2014 art. 5º VIII (definição de registros de acesso: data/hora + IP)

### Tertiary (LOW confidence)
- Estimativas de idade/downloads de pacotes (treinamento, não verificadas)

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — versões verificadas via pip index nesta sessão; slopcheck 6/6 OK
- Architecture: HIGH — baseada no schema e código reais da Fase 3 (lidos no codebase)
- Marco Civil compliance: MEDIUM — texto legal citado, mas interpretação (A1, A5) é assunção a confirmar
- Pitfalls: MEDIUM — derivados de experiência com o stack, não de fontes primárias

**Research date:** 2026-11-27
**Valid until:** 2027-01-27 (stack estável; re-verificar fastapi se >0.166)
