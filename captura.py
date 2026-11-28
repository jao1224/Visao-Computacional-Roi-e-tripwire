import time

import cv2

BACKOFF_BASE_SEG = 1.0
BACKOFF_MAX_SEG = 30.0
STALE_SEG = 5.0


def abrir_fonte(fonte):
    """Abre uma fonte de vídeo por índice de webcam (int), arquivo ou URL RTSP (str)."""
    cap = cv2.VideoCapture(fonte)
    # Sem isso, RTSP acumula quadros quando o loop processa a 5 FPS.
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return cap


def capturar(cap):
    """Lê um frame e devolve (frame, capture_ts), carimbando o tempo na captura."""
    ok, frame = cap.read()
    if not ok:
        return None, None
    capture_ts = time.time()
    return frame, capture_ts


class Fonte:
    """Uma câmera com reconexão: falha de leitura ou stream parado dispara backoff."""

    def __init__(self, fonte):
        self.fonte = fonte
        self.cap = None
        self.falhas = 0
        self.proxima_tentativa = 0.0
        self._ultimo_pos_ms = None
        self._ultimo_avanco = time.time()

    def abrir(self):
        self.cap = abrir_fonte(self.fonte)
        self._ultimo_pos_ms = None
        self._ultimo_avanco = time.time()
        return self.cap.isOpened()

    def ler(self):
        """Devolve (frame, capture_ts) ou None; no None já agendou a reconexão."""
        frame, capture_ts = capturar(self.cap)
        if frame is None:
            self.falhar()
            return None

        agora = time.time()
        if isinstance(self.fonte, str):
            pos_ms = self.cap.get(cv2.CAP_PROP_POS_MSEC)
            if pos_ms > (self._ultimo_pos_ms if self._ultimo_pos_ms is not None else -1):
                self._ultimo_pos_ms = pos_ms
                self._ultimo_avanco = agora
            elif self._ultimo_pos_ms is not None and self._ultimo_pos_ms > 0 and \
                    agora - self._ultimo_avanco > STALE_SEG:
                print(f'[Aviso] Stream parado: {self.fonte}')
                self.falhar()
                return None
        self.falhas = 0
        return frame, capture_ts

    def falhar(self):
        """Fecha a captura e devolve o atraso exponencial até a próxima tentativa."""
        if self.cap is not None:
            self.cap.release()
            self.cap = None
        self.falhas += 1
        espera = min(BACKOFF_MAX_SEG, BACKOFF_BASE_SEG * 2 ** (self.falhas - 1))
        self.proxima_tentativa = time.time() + espera
        return espera

    def pode_tentar(self):
        return time.time() >= self.proxima_tentativa

    def fechar(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None
