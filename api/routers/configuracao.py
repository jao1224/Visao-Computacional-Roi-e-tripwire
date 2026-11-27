# api/routers/configuracao.py — câmeras e zonas somente-leitura
from fastapi import APIRouter

from api.db import conexao
from api.schemas import Camera, Zona

router = APIRouter(prefix="/config", tags=["configuracao"])


@router.get("/cameras", response_model=list[Camera])
def listar_cameras():
    with conexao() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, codigo_camera, nome, localizacao, is_active FROM cameras")
            rows = cur.fetchall()
    return [
        Camera(id=r[0], codigo_camera=r[1], nome=r[2], localizacao=r[3], is_active=r[4])
        for r in rows
    ]


@router.get("/zonas", response_model=list[Zona])
def listar_zonas():
    with conexao() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, codigo_zona, nome, tipo_zona, capacidade_maxima FROM zonas")
            rows = cur.fetchall()
    return [
        Zona(id=r[0], codigo_zona=r[1], nome=r[2], tipo_zona=r[3], capacidade_maxima=r[4])
        for r in rows
    ]
