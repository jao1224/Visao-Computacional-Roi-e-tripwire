# api/routers/metricas.py — endpoints somente-leitura sobre agregados da Fase 3
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Query

from api.db import conexao
from api.schemas import OcupacaoAtual, PontoSerie, ItemHistograma

router = APIRouter(prefix="/metricas", tags=["metricas"])


@router.get("/ocupacao", response_model=list[OcupacaoAtual])
def ocupacao_atual(zona_id: Optional[int] = None):
    """Ocupação mais recente por zona."""
    with conexao() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT z.id, z.codigo_zona, m.ocupacao_media, m.ocupacao_maxima,
                       m.pct_area_media, m.janela_inicio, m.janela_fim
                FROM zonas z
                CROSS JOIN LATERAL (
                    SELECT ocupacao_media, ocupacao_maxima, pct_area_media, janela_inicio, janela_fim
                    FROM metricas_fluxo_zona m
                    WHERE m.zona_id = z.id
                    ORDER BY janela_fim DESC
                    LIMIT 1
                ) m
                WHERE (%s::int IS NULL OR z.id = %s)
                ORDER BY z.id
                """,
                (zona_id, zona_id),
            )
            rows = cur.fetchall()
    return [
        OcupacaoAtual(
            zona_id=r[0],
            codigo_zona=r[1],
            ocupacao_media=r[2] or 0.0,
            ocupacao_maxima=r[3] or 0,
            pct_area_media=r[4] or 0.0,
            janela_inicio=r[5],
            janela_fim=r[6],
        )
        for r in rows
    ]


@router.get("/series", response_model=list[PontoSerie])
def series_temporais(
    zona_id: int,
    granularidade: str = Query("hour", pattern="^(minute|hour|day)$"),
    inicio: Optional[datetime] = None,
    fim: Optional[datetime] = None,
):
    """Séries temporais agregadas por granularidade."""
    with conexao() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT date_trunc(%s, janela_inicio) AS periodo,
                       AVG(ocupacao_media), MAX(ocupacao_maxima), AVG(pct_area_media), COUNT(*)
                FROM metricas_fluxo_zona
                WHERE zona_id = %s
                  AND (%s::timestamptz IS NULL OR janela_inicio >= %s)
                  AND (%s::timestamptz IS NULL OR janela_fim <= %s)
                GROUP BY periodo
                ORDER BY periodo
                """,
                (granularidade, zona_id, inicio, inicio, fim, fim),
            )
            rows = cur.fetchall()
    return [
        PontoSerie(
            periodo=r[0],
            ocupacao_media=float(r[1] or 0.0),
            ocupacao_maxima=int(r[2] or 0),
            pct_area_media=float(r[3] or 0.0),
            total_registros=r[4],
        )
        for r in rows
    ]


@router.get("/histograma", response_model=list[ItemHistograma])
def histograma_ocupacao(
    zona_id: int,
    inicio: Optional[datetime] = None,
    fim: Optional[datetime] = None,
):
    """Distribuição da ocupação em faixas percentuais, no mesmo período da série."""
    with conexao() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    CASE
                        WHEN pct_area_media < 25  THEN '0-25%%'
                        WHEN pct_area_media < 50  THEN '25-50%%'
                        WHEN pct_area_media < 75  THEN '50-75%%'
                        ELSE '75-100%%'
                    END AS faixa,
                    COUNT(*) AS contagem
                FROM metricas_fluxo_zona
                WHERE zona_id = %s
                  AND (%s::timestamptz IS NULL OR janela_inicio >= %s)
                  AND (%s::timestamptz IS NULL OR janela_fim <= %s)
                GROUP BY faixa
                """,
                (zona_id, inicio, inicio, fim, fim),
            )
            rows = cur.fetchall()
    contagens = dict(rows)
    # Faixas vazias também aparecem: "0-25%" é o rótulo, não 0,25% de ocupação.
    return [ItemHistograma(faixa=f, contagem=contagens.get(f, 0))
            for f in ("0-25%", "25-50%", "50-75%", "75-100%")]
