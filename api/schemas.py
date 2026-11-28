# api/schemas.py — modelos de resposta (zero campos por-pessoa)
from pydantic import BaseModel
from datetime import datetime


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
