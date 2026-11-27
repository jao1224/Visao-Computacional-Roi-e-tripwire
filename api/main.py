# api/main.py
from fastapi import FastAPI

from api.middleware import LogAcessoMiddleware
from api.routers import metricas, configuracao

app = FastAPI(title="Analytics de Fluxo — API de Métricas", version="0.1.0")
app.add_middleware(LogAcessoMiddleware)
app.include_router(metricas.router)
app.include_router(configuracao.router)


@app.get("/health")
def health():
    return {"status": "ok"}
