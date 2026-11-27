# api/middleware.py — LogAcessoMiddleware (Marco Civil art. 15)
import sys

from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from api.db import conexao


def _registrar_acesso(ip, metodo, caminho, status):
    try:
        with conexao() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO logs_acesso_api (ip, metodo, caminho, status_http) "
                    "VALUES (%s, %s, %s, %s)",
                    (ip, metodo, caminho, status),
                )
            conn.commit()
    except Exception as erro:
        # Avisa em vez de engolir: sem log não há conformidade com o art. 15.
        print(f'[Aviso] Falha ao registrar log de acesso: {erro}', file=sys.stderr)


class LogAcessoMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        ip = request.client.host if request.client else "desconhecido"
        await run_in_threadpool(
            _registrar_acesso, ip, request.method, request.url.path, response.status_code
        )
        return response
