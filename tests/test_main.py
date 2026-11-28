import os
from types import SimpleNamespace

import main

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_sem_argumento_webcam_0():
    assert main.resolver_fonte([]) == 0


def test_indice_vira_int():
    resultado = main.resolver_fonte(['1'])
    assert resultado == 1
    assert isinstance(resultado, int)


def test_caminho_existente(caminho_video_amostra):
    assert main.resolver_fonte([caminho_video_amostra]) == caminho_video_amostra


def test_caminho_inexistente_none(capsys):
    assert main.resolver_fonte(['nao_existe.mp4']) is None
    saida = capsys.readouterr().out
    assert '[Erro]' in saida


def test_resolver_fonte_rtsp():
    assert main.resolver_fonte(['rtsp://localhost:8554/cam0']) == 'rtsp://localhost:8554/cam0'


def test_resolver_fontes_multiplas(caminho_video_amostra):
    fontes = main.resolver_fontes(['0', caminho_video_amostra, 'rtsp://host/cam1'])
    assert fontes == [0, caminho_video_amostra, 'rtsp://host/cam1']
    assert main.resolver_fontes([]) == [0]


def test_resolver_modelo_usa_candidatos():
    inexistente = os.path.join(RAIZ, 'nao_existe_xyz.pt')
    real = os.path.abspath(__file__)
    assert main.resolver_modelo([inexistente, real]) == real
    assert main.resolver_modelo([inexistente]) is None


def test_importa_modulos():
    caminho = os.path.join(RAIZ, 'main.py')
    with open(caminho, encoding='utf-8') as arquivo:
        conteudo = arquivo.read()
    for token in ['import captura', 'import rastreio', 'import overlay']:
        assert token in conteudo


def test_queda_fecha_dwell_e_reconcilia():
    class JanelaFalsa:
        def __init__(self):
            self.dwell = []

        def adicionar_dwell(self, concluidos):
            self.dwell.extend(concluidos)

    cam = SimpleNamespace(
        janela=JanelaFalsa(),
        track_states={1: {'dwell_inicio': {'hall': 100.0}, 'ultimo_frame_visto': 0}},
        frame_idx=0,
        estado={'dia_atual': None,
                'hall': {'ocupacao': 3, 'entradas': 1, 'saidas': 0,
                         'ultima_ocupacao_ts': 123.0, 'pct_area': 5.0}},
    )
    main.registrar_queda(cam, agora=110.0)

    assert cam.janela.dwell == [('hall', 10.0)]
    assert cam.estado['hall']['ocupacao'] == 0
    assert cam.estado['hall']['entradas'] == 0
    assert cam.estado['hall']['ultima_ocupacao_ts'] is None
    assert cam.track_states == {}


def test_hot_loop_continua_sem_sql():
    with open(os.path.join(RAIZ, 'main.py'), encoding='utf-8') as arquivo:
        conteudo = arquivo.read()
    for token in ['psycopg2', 'cursor', '.execute(', 'commit(']:
        assert token not in conteudo
