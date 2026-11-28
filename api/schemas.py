# api/schemas.py — modelos de resposta (zero campos por-pessoa)
from pydantic import BaseModel
from datetime import datetime
from typing import Optional


class OcupacaoAtual(BaseModel):
    zona_id: int
    codigo_zona: str
    ocupacao_media: float
    ocupacao_maxima: int
    pct_area_media: float
    janela_inicio: datetime
    janela_fim: datetime


class PontoSerie(BaseModel):
    periodo: datetime
    ocupacao_media: float
    ocupacao_maxima: int
    pct_area_media: float
    total_registros: int


class ItemHistograma(BaseModel):
    faixa: str
    contagem: int


class HeatmapAgregado(BaseModel):
    camera_id: int
    grade_x: int
    grade_y: int
    contador: int
    janela_inicio: datetime
    janela_fim: datetime


class DwellAgregado(BaseModel):
    zona_id: int
    n_permanencias: int
    soma_segundos: int
    min_segundos: Optional[int]
    max_segundos: Optional[int]
    janela_inicio: datetime
    janela_fim: datetime


class Camera(BaseModel):
    id: int
    codigo_camera: str
    nome: str
    localizacao: str
    is_active: bool


class Zona(BaseModel):
    id: int
    codigo_zona: str
    nome: str
    tipo_zona: str
    capacidade_maxima: int
