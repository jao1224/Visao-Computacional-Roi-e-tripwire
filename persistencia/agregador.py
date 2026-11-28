"""Agregação por janela em RAM — só números agregados saem daqui, nada por pessoa."""

import time
from datetime import datetime, timezone


class JanelaAgregada:
    """Acumula ocupação, densidade por célula e permanências até fechar a janela."""

    def __init__(self, janela_segundos=60, camera_id=None, grade=(8, 6)):
        self.janela_segundos = janela_segundos
        self.inicio = time.time()
        self.dados_por_zona = {}
        self.camera_id = camera_id
        self.grade_x, self.grade_y = grade
        self.celulas = {}
        self.dwell_por_zona = {}

    def adicionar(self, codigo_zona, ocupacao, pct_area):
        self.dados_por_zona.setdefault(codigo_zona, ([], []))
        self.dados_por_zona[codigo_zona][0].append(ocupacao)
        self.dados_por_zona[codigo_zona][1].append(pct_area)

    def adicionar_frame(self, caixas, frame_shape):
        """Conta detecções por célula da grade; descarta a posição individual na saída."""
        if not self.camera_id:
            return
        h, w = frame_shape[:2]
        if h <= 0 or w <= 0:
            return
        for _tid, (x1, _y1, x2, y2), _conf in caixas:
            x = min(max((x1 + x2) / 2.0, 0.0), w - 1)
            y = min(max(y2, 0.0), h - 1)
            gx = min(self.grade_x - 1, int(x * self.grade_x / w))
            gy = min(self.grade_y - 1, int(y * self.grade_y / h))
            chave = (gx, gy)
            self.celulas[chave] = self.celulas.get(chave, 0) + 1

    def adicionar_dwell(self, concluidos):
        """Recebe (codigo_zona, segundos) efêmeros e guarda só contagem/soma/mín/máx."""
        for codigo_zona, segundos in concluidos:
            inteiro = int(round(segundos))
            if inteiro <= 0:
                continue
            acc = self.dwell_por_zona.setdefault(codigo_zona, [0, 0, inteiro, inteiro])
            acc[0] += 1
            acc[1] += inteiro
            acc[2] = min(acc[2], inteiro)
            acc[3] = max(acc[3], inteiro)

    def deve_fechar(self, agora=None):
        agora = time.time() if agora is None else agora
        return (agora - self.inicio) >= self.janela_segundos

    def fechar_janela(self):
        """Fecha a janela, descarta os valores individuais e devolve eventos agregados."""
        agora = time.time()
        janela_inicio = datetime.fromtimestamp(self.inicio, tz=timezone.utc)
        janela_fim = datetime.fromtimestamp(agora, tz=timezone.utc)
        eventos = []
        for codigo_zona, (ocupacoes, pct_areas) in self.dados_por_zona.items():
            if not ocupacoes:
                continue
            eventos.append({
                'codigo_zona': codigo_zona,
                'janela_inicio': janela_inicio,
                'janela_fim': janela_fim,
                'ocupacao_media': round(sum(ocupacoes) / len(ocupacoes), 3),
                'ocupacao_maxima': int(round(max(ocupacoes))),
                'pct_area_media': round(sum(pct_areas) / len(pct_areas), 3) if pct_areas else 0.0,
            })
        if self.camera_id and self.celulas:
            eventos.append({
                'codigo_camera': self.camera_id,
                'janela_inicio': janela_inicio,
                'janela_fim': janela_fim,
                'grade': [self.grade_x, self.grade_y],
                'celulas': [[gx, gy, n] for (gx, gy), n in sorted(self.celulas.items())],
            })
        for codigo_zona, (n, soma, minimo, maximo) in self.dwell_por_zona.items():
            eventos.append({
                'codigo_zona': codigo_zona,
                'janela_inicio': janela_inicio,
                'janela_fim': janela_fim,
                'n_permanencias': n,
                'soma_segundos': soma,
                'min_segundos': minimo,
                'max_segundos': maximo,
            })
        self.inicio = agora
        self.dados_por_zona = {}
        self.celulas = {}
        self.dwell_por_zona = {}
        return eventos
