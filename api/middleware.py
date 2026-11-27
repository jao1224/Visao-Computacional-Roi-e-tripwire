# api/middleware.py — LogAcessoMiddleware (Marco Civil art. 15)
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from api.db import get_conn

class LogAcessoMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        ip = request.client.host if request.client else "desconhecido"
        try:
            conn = get_conn()
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO logs_acesso_api (ip, metodo, caminho, status_http) "
                    "VALUES (%s, %s, %s, %s)",
                    (ip, request.method, request.url.path, response.status_code),
                )
            conn.commit()
            conn.close()
        except Exception:
            pass  # shortcut: falha silenciosa no log não derruba o request
        return response
