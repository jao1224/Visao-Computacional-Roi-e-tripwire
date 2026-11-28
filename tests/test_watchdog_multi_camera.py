import captura


class _CapFalsa:
    def __init__(self, pos_ms=0):
        self.pos_ms = pos_ms
        self.releases = 0

    def isOpened(self):
        return True

    def get(self, _prop):
        return self.pos_ms

    def release(self):
        self.releases += 1


def test_backoff_exponencial_com_teto(monkeypatch):
    agora = [1000.0]
    monkeypatch.setattr(captura.time, 'time', lambda: agora[0])
    fonte = captura.Fonte('rtsp://host/cam')

    assert [fonte.falhar() for _ in range(6)] == [1.0, 2.0, 4.0, 8.0, 16.0, 30.0]
    assert not fonte.pode_tentar()
    agora[0] += 31.0
    assert fonte.pode_tentar()


def test_leitura_com_sucesso_zera_backoff(monkeypatch):
    agora = [1000.0]
    monkeypatch.setattr(captura.time, 'time', lambda: agora[0])
    monkeypatch.setattr(captura, 'abrir_fonte', lambda _: _CapFalsa())
    monkeypatch.setattr(captura, 'capturar', lambda _cap: (object(), agora[0]))

    fonte = captura.Fonte(0)
    assert fonte.abrir()
    fonte.falhar()
    assert fonte.falhas == 1
    assert fonte.ler() is not None
    assert fonte.falhas == 0


def test_falha_de_leitura_fecha_cap_e_agenda_reconexao(monkeypatch):
    agora = [1000.0]
    monkeypatch.setattr(captura.time, 'time', lambda: agora[0])
    cap = _CapFalsa()
    monkeypatch.setattr(captura, 'abrir_fonte', lambda _: cap)
    monkeypatch.setattr(captura, 'capturar', lambda _cap: (None, None))

    fonte = captura.Fonte('rtsp://host/cam')
    assert fonte.abrir()
    assert fonte.ler() is None
    assert cap.releases == 1
    assert fonte.cap is None
    assert fonte.falhas == 1
    assert not fonte.pode_tentar()


def test_stream_rtsp_parado_e_detectado(monkeypatch):
    agora = [1000.0]
    monkeypatch.setattr(captura.time, 'time', lambda: agora[0])
    monkeypatch.setattr(captura, 'abrir_fonte', lambda _: _CapFalsa(pos_ms=500.0))
    monkeypatch.setattr(captura, 'capturar', lambda _cap: (object(), agora[0]))

    fonte = captura.Fonte('rtsp://host/cam')
    assert fonte.abrir()
    assert fonte.ler() is not None

    agora[0] += captura.STALE_SEG + 1.0
    assert fonte.ler() is None
    assert fonte.falhas == 1


def test_webcam_com_imagem_estatica_nao_e_stale(monkeypatch):
    agora = [1000.0]
    monkeypatch.setattr(captura.time, 'time', lambda: agora[0])
    monkeypatch.setattr(captura, 'abrir_fonte', lambda _: _CapFalsa(pos_ms=0))
    monkeypatch.setattr(captura, 'capturar', lambda _cap: (object(), agora[0]))

    fonte = captura.Fonte(0)
    assert fonte.abrir()
    agora[0] += captura.STALE_SEG + 1.0
    assert fonte.ler() is not None
    assert fonte.falhas == 0
