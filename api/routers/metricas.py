# api/routers/metricas.py — endpoints somente-leitura sobre agregados da Fase 3
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Query

from api.db import get_conn
from api.schemas import OcupacaoAtual, PontoSerie, ItemHistograma

router = APIRouter(prefix="/metricas", tags=["metricas"])


@router.get("/ocupacao", response_model=list[OcupacaoAtual])
def ocupacao_atual(zona_id: Optional[int] = None):
    """Ocupação mais recente por zona."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            if zona_id:
                cur.execute(
                    """
                    SELECT DISTINCT ON (m.zona_id)
                        m.zona_id, z.codigo_zona, m.ocupacao_media, m.pct_area_media,
                        m.janela_inicio, m.janela_fim
                    FROM metricas_fluxo_zona m
                    JOIN zonas z ON z.id = m.zona_id
                    WHERE m.zona_id = %s
                    ORDER BY m.zona_id, m.janela_fim DESC
                    """,
                    (zona_id,),
                )
            else:
                cur.execute(
                    """
                    SELECT DISTINCT ON (m.zona_id)
                        m.zona_id, z.codigo_zona, m.ocupacao_media, m.pct_area_media,
                        m.janela_inicio, m.janela_fim
                    FROM metricas_fluxo_zona m
                    JOIN zonas z ON z.id = m.zona_id
                    ORDER BY m.zona_id, m.janela_fim DESC
                    """
                )
            rows = cur.fetchall()
    finally:
        conn.close()
    return [
        OcupacaoAtual(
            zona_id=r[0],
            codigo_zona=r[1],
            ocupacao_media=r[2] or 0.0,
            pct_area_media=r[3] or 0.0,
            janela_inicio=r[4],
            janela_fim=r[5],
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
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT date_trunc(%s, janela_inicio) AS periodo,
                       AVG(ocupacao_media), AVG(pct_area_media), COUNT(*)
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
    finally:
        conn.close()
    return [
        PontoSerie(
            periodo=r[0],
            ocupacao_media=float(r[1] or 0.0),
            pct_area_media=float(r[2] or 0.0),
            total_registros=r[3],
        )
        for r in rows
    ]


@router.get("/histograma", response_model=list[ItemHistograma])
def histograma_ocupacao(zona_id: int):
    """Distribuição da ocupação em faixas percentuais."""
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    CASE
                        WHEN pct_area_media < 25  THEN '0-25%'
                        WHEN pct_area_media < 50  THEN '25-50%'
                        WHEN pct_area_media < 75  THEN '50-75%'
                        ELSE '75-100%'
                    END AS faixa,
                    COUNT(*) AS contagem
                FROM metricas_fluxo_zona
                WHERE zona_id = %s
                GROUP BY faixa
                ORDER BY faixa
                """,
                (zona_id,),
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    return [ItemHistograma(faixa=r[0], contagem=r[1]) for r in rows]
