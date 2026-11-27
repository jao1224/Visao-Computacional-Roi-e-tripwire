# api/routers/ws.py — WebSocket de ocupação ao vivo (uma consulta para todos os clientes)
import asyncio
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool
from starlette.websockets import WebSocketDisconnected

from api.db import conexao

router = APIRouter(tags=["websocket"])

INTERVALO_SEGUNDOS = 2
clientes: set[WebSocket] = set()
_tarefa: asyncio.Task | None = None


def _consultar_ocupacao():
    with conexao() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT z.id, z.codigo_zona, z.nome,
                       m.ocupacao_media, m.ocupacao_maxima, m.pct_area_media, m.janela_fim
                FROM zonas z
                CROSS JOIN LATERAL (
                    SELECT ocupacao_media, ocupacao_maxima, pct_area_media, janela_fim
                    FROM metricas_fluxo_zona m
                    WHERE m.zona_id = z.id
                    ORDER BY janela_fim DESC
                    LIMIT 1
                ) m
                ORDER BY z.id
                """
            )
            return cur.fetchall()


def _payload(rows):
    return json.dumps([
        {
            "zona_id": r[0],
            "codigo_zona": r[1],
            "nome": r[2],
            "ocupacao_media": float(r[3] or 0),
            "ocupacao_maxima": int(r[4] or 0),
            "pct_area_media": float(r[5] or 0),
            "janela_fim": r[6].isoformat() if r[6] else None,
        }
        for r in rows
    ])


async def _transmitir():
    global _tarefa
    try:
        while clientes:
            try:
                rows = await run_in_threadpool(_consultar_ocupacao)
            except Exception:
                rows = []  # shortcut: banco fora do ar envia vazio, cliente marca STALE
            texto = _payload(rows)
            for cliente in list(clientes):
                try:
                    await cliente.send_text(texto)
                except Exception:
                    clientes.discard(cliente)
            await asyncio.sleep(INTERVALO_SEGUNDOS)
    finally:
        _tarefa = None


@router.websocket("/ws")
async def ocupacao_ao_vivo(websocket: WebSocket):
    global _tarefa
    await websocket.accept()
    clientes.add(websocket)
    if _tarefa is None or _tarefa.done():
        _tarefa = asyncio.create_task(_transmitir())
    try:
        while True:
            await websocket.receive()  # só para detectar desconexão
    except (WebSocketDisconnect, WebSocketDisconnected):
        pass
    finally:
        clientes.discard(websocket)
        if not clientes and _tarefa is not None:
            _tarefa.cancel()
            _tarefa = None
