# api/main.py
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from api.middleware import LogAcessoMiddleware
from api.routers import metricas, configuracao, ws as ws_router

app = FastAPI(title="Analytics de Fluxo — API de Métricas", version="0.1.0")
app.add_middleware(LogAcessoMiddleware)


@app.middleware("http")
async def dashboard_sem_cache(request, call_next):
    resposta = await call_next(request)
    if request.url.path.startswith("/dashboard"):
        resposta.headers["Cache-Control"] = "no-store"
    return resposta


app.include_router(metricas.router)
app.include_router(configuracao.router)
app.include_router(ws_router.router)

_dashboard_dir = Path(__file__).parent / "dashboard"
if _dashboard_dir.exists():
    app.mount("/dashboard", StaticFiles(directory=_dashboard_dir, html=True), name="dashboard")


@app.get("/health")
def health():
    return {"status": "ok"}
