"""Privacidade e isolamento da persistência: fila, agregador e batch writer."""

import os

import pytest

from persistencia import batch_writer as bw
from persistencia.agregador import JanelaAgregada
from persistencia.fila import FilaAgregados

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHAVES_VETADAS = ['track_id', 'session_id', 'id_rastreio_local', 'embedding', 'rota', 'jornada']

EVENTO_VALIDO = {
    'codigo_zona': 'hall',
    'janela_inicio': '2026-10-28T10:00:00+00:00',
    'janela_fim': '2026-10-28T10:01:00+00:00',
    'ocupacao_media': 3.0,
    'ocupacao_maxima': 4,
    'pct_area_media': 12.5,
}


@pytest.mark.parametrize('chave', CHAVES_VETADAS)
def test_fila_rejeita_chave_por_pessoa(chave):
    fila = FilaAgregados()
    with pytest.raises(ValueError):
        fila.put({**EVENTO_VALIDO, chave: 'x'})
    assert fila.qsize() == 0


def test_fila_aceita_evento_agregado():
    fila = FilaAgregados()
    fila.put(EVENTO_VALIDO)
    assert fila.get(timeout=1) == EVENTO_VALIDO


def test_agregador_so_devolve_medias_por_janela():
    janela = JanelaAgregada(janela_segundos=60)
    for ocupacao, pct in [(2, 10.0), (4, 20.0), (6, 30.0)]:
        janela.adicionar('hall', ocupacao, pct)

    eventos = janela.fechar_janela()

    assert len(eventos) == 1
    evento = eventos[0]
    assert evento['codigo_zona'] == 'hall'
    assert evento['ocupacao_media'] == 4.0
    assert evento['ocupacao_maxima'] == 6
    assert evento['pct_area_media'] == 20.0
    for chave in CHAVES_VETADAS:
        assert chave not in evento
    # valores individuais descartados após o fechamento
    assert janela.dados_por_zona == {}


def test_agregador_registra_maximo_quando_pessoa_aparece_pouco():
    janela = JanelaAgregada(janela_segundos=60)
    for ocupacao in [1, 0, 0, 0]:
        janela.adicionar('hall', ocupacao, 12.5)

    evento = janela.fechar_janela()[0]
    assert evento['ocupacao_media'] == 0.25
    assert evento['ocupacao_maxima'] == 1


def test_agregador_nao_fecha_antes_da_janela():
    janela = JanelaAgregada(janela_segundos=60)
    assert not janela.deve_fechar(agora=janela.inicio + 59)
    assert janela.deve_fechar(agora=janela.inicio + 60)


@pytest.mark.parametrize('arquivo', ['main.py', 'zona.py'])
def test_hot_path_sem_sql(arquivo):
    with open(os.path.join(RAIZ, arquivo), encoding='utf-8') as f:
        conteudo = f.read()
    for token in ['psycopg2', 'cursor', '.execute(', 'commit(', 'execute_values']:
        assert token not in conteudo, f'{token} no hot-path ({arquivo})'


def test_writer_e_thread_daemon_com_on_conflict():
    assert bw.BatchWriter(FilaAgregados()).daemon is True
    assert 'ON CONFLICT' in bw.SQL_METRICAS
    assert 'metricas_fluxo_zona' in bw.SQL_METRICAS


def test_writer_recusa_lote_com_dado_por_pessoa():
    writer = bw.BatchWriter(FilaAgregados())
    with pytest.raises(ValueError):
        writer.gravar_lote([{**EVENTO_VALIDO, 'track_id': 7}])


class _CursorFalso:
    def __init__(self, linhas=None):
        self.sqls = []
        self._linhas = [('hall', 1)] if linhas is None else linhas

    def execute(self, sql, params=None):
        self.sqls.append((sql, params))

    def fetchall(self):
        return self._linhas

    def close(self):
        pass


class _ConnFalsa:
    def __init__(self, cursor):
        self._cursor = cursor
        self.commitou = False
        self.closed = False

    def cursor(self):
        return self._cursor

    def commit(self):
        self.commitou = True

    def close(self):
        self.closed = True


def test_writer_troca_codigo_de_zona_pelo_id_numerico(monkeypatch):
    cursor = _CursorFalso()
    conn = _ConnFalsa(cursor)
    monkeypatch.setattr(bw.psycopg2, 'connect', lambda **_: conn)
    inseridos = {}
    monkeypatch.setattr(bw, 'execute_values', lambda cur, sql, values: inseridos.update(sql=sql, values=values))

    bw.BatchWriter(FilaAgregados()).gravar_lote([EVENTO_VALIDO])

    assert conn.commitou is True
    assert inseridos['values'] == [
        (1, EVENTO_VALIDO['janela_inicio'], EVENTO_VALIDO['janela_fim'], 3.0, 12.5, 4)
    ]
    # zona já existe: o writer nunca cria cadastro por conta própria
    assert not any('INSERT INTO zonas' in sql for sql, _ in cursor.sqls)


def test_writer_ignora_zona_nao_cadastrada(monkeypatch):
    cursor = _CursorFalso(linhas=[])
    monkeypatch.setattr(bw.psycopg2, 'connect', lambda **_: _ConnFalsa(cursor))
    inseridos = []
    monkeypatch.setattr(bw, 'execute_values', lambda cur, sql, values: inseridos.extend(values))

    bw.BatchWriter(FilaAgregados()).gravar_lote([EVENTO_VALIDO])

    assert inseridos == []


def test_writer_mantem_pendentes_e_reconecta_no_retry(monkeypatch):
    chamadas = {'n': 0}

    def connect_instavel(**_):
        chamadas['n'] += 1
        if chamadas['n'] == 1:
            raise RuntimeError('banco fora')
        return _ConnFalsa(_CursorFalso())

    monkeypatch.setattr(bw.psycopg2, 'connect', connect_instavel)
    gravados = []
    monkeypatch.setattr(bw, 'execute_values', lambda cur, sql, values: gravados.extend(values))
    monkeypatch.setattr(bw.time, 'sleep', lambda _: None)

    writer = bw.BatchWriter(FilaAgregados())
    writer._pendentes.extend([EVENTO_VALIDO])

    writer._drenar()  # primeira tentativa falha
    assert len(writer._pendentes) == 1
    assert gravados == []

    writer._drenar()  # segunda tentativa reconecta e grava
    assert len(writer._pendentes) == 0
    assert len(gravados) == 1
    assert chamadas['n'] == 2


def test_writer_descarta_excedente_quando_retry_fica_cheio(monkeypatch):
    monkeypatch.setattr(bw.psycopg2, 'connect', lambda **_: (_ for _ in ()).throw(RuntimeError('fora')))
    monkeypatch.setattr(bw.time, 'sleep', lambda _: None)

    writer = bw.BatchWriter(FilaAgregados(), max_pendentes=2)
    writer._pendentes.extend([{**EVENTO_VALIDO, 'ocupacao_media': i} for i in range(4)])

    writer._drenar()

    assert len(writer._pendentes) == 2
    assert [ev['ocupacao_media'] for ev in writer._pendentes] == [2, 3]


def test_seed_le_zonas_do_yaml():
    from db.seed import linhas_de_config

    cameras, zonas = linhas_de_config()

    assert ('camera_0', 'camera_0', 'camera_0') in cameras
    assert ('camera_1', 'camera_1', 'camera_1') in cameras
    hall = next(z for z in zonas if z[0] == 'hall')
    assert any(z[0] == 'hall_secundario' for z in zonas)
    assert hall[2] == 'roi'
    assert hall[4] == 50
    assert len(__import__('json').loads(hall[3])) == 4


@pytest.mark.skipif(os.getenv('DB_TESTE') != '1',
                    reason='defina DB_TESTE=1 (e DB_*) para validar contra PostgreSQL real')
def test_gravacao_real_contra_postgres():
    """Valida o SQL de verdade: schema, seed, gravação e reentrega idempotente."""
    from db.seed import main as seed

    conn = bw.psycopg2.connect(**bw.get_conn_params())
    try:
        with open(os.path.join(RAIZ, 'db', 'schema.sql'), encoding='utf-8') as f:
            cur = conn.cursor()
            cur.execute(f.read())
        conn.commit()
        with conn.cursor() as cur_limpeza:
            cur_limpeza.execute(
                'DELETE FROM metricas_fluxo_zona WHERE janela_inicio = %s AND janela_fim = %s',
                (EVENTO_VALIDO['janela_inicio'], EVENTO_VALIDO['janela_fim']),
            )
        conn.commit()
        seed()  # cadastro explícito das zonas antes de gravar
        writer = bw.BatchWriter(FilaAgregados())
        writer.gravar_lote([EVENTO_VALIDO])
        writer.gravar_lote([EVENTO_VALIDO])  # idempotência
        janela = (EVENTO_VALIDO['janela_inicio'], EVENTO_VALIDO['janela_fim'])
        cur.execute(
            'SELECT count(*) FROM metricas_fluxo_zona m JOIN zonas z ON z.id = m.zona_id '
            'WHERE z.codigo_zona = %s AND m.janela_inicio = %s AND m.janela_fim = %s',
            (EVENTO_VALIDO['codigo_zona'], *janela))
        assert cur.fetchone()[0] == 1
        cur.execute(
            'DELETE FROM metricas_fluxo_zona WHERE janela_inicio = %s AND janela_fim = %s',
            janela)
        conn.commit()
    finally:
        conn.close()


def test_agregador_heatmap_e_dwell_sem_dados_por_pessoa():
    janela = JanelaAgregada(janela_segundos=60, camera_id='camera_0', grade=(2, 2))
    janela.adicionar_frame(
        [(7, (10, 10, 30, 40), 0.9), (8, (70, 10, 90, 40), 0.9),
         (9, (30, 60, 50, 90), 0.8)],
        (100, 100),
    )
    janela.adicionar_dwell([('hall', 12.4), ('hall', 7), ('hall', 0.1)])

    eventos = janela.fechar_janela()
    heat = next(ev for ev in eventos if 'celulas' in ev)
    dwell = next(ev for ev in eventos if 'n_permanencias' in ev)

    assert heat['codigo_camera'] == 'camera_0'
    assert heat['grade'] == [2, 2]
    assert [tuple(c) for c in heat['celulas']] == [(0, 0, 1), (0, 1, 1), (1, 0, 1)]
    assert (dwell['n_permanencias'], dwell['soma_segundos']) == (2, 19)
    assert (dwell['min_segundos'], dwell['max_segundos']) == (7, 12)
    for ev in eventos:
        for chave in CHAVES_VETADAS:
            assert chave not in ev
    assert janela.celulas == {}
    assert janela.dwell_por_zona == {}


class _CursorComCameras(_CursorFalso):
    def fetchall(self):
        if self.sqls and 'FROM cameras' in self.sqls[-1][0]:
            return [('camera_0', 3)]
        return super().fetchall()


def test_writer_grava_heatmap_e_dwell_agregados(monkeypatch):
    conn = _ConnFalsa(_CursorComCameras())
    monkeypatch.setattr(bw.psycopg2, 'connect', lambda **_: conn)
    gravados = []
    monkeypatch.setattr(bw, 'execute_values', lambda cur, sql, values: gravados.append((sql, values)))

    inicio, fim = '2026-10-28T10:00:00+00:00', '2026-10-28T10:01:00+00:00'
    bw.BatchWriter(FilaAgregados()).gravar_lote([
        {'codigo_camera': 'camera_0', 'janela_inicio': inicio, 'janela_fim': fim,
         'grade': [2, 2], 'celulas': [[0, 1, 4]]},
        {'codigo_zona': 'hall', 'janela_inicio': inicio, 'janela_fim': fim,
         'n_permanencias': 2, 'soma_segundos': 19, 'min_segundos': 7, 'max_segundos': 12},
    ])

    assert conn.commitou is True
    assert len(gravados) == 2
    assert gravados[0][0] is bw.SQL_HEATMAP
    assert gravados[0][1] == [(3, inicio, fim, 0, 1, 4)]
    assert gravados[1][0] is bw.SQL_DWELL
    assert gravados[1][1] == [(1, inicio, fim, 2, 19, 7, 12)]


@pytest.mark.skipif(os.getenv('DB_TESTE') != '1',
                    reason='defina DB_TESTE=1 (e DB_*) para validar contra PostgreSQL real')
def test_writer_grava_heatmap_e_dwell_no_banco_e_api_le():
    from fastapi.testclient import TestClient

    from api.main import app
    from db.seed import main as seed

    inicio = '2099-02-01T00:00:00+00:00'
    fim = '2099-02-01T00:01:00+00:00'
    conn = bw.psycopg2.connect(**bw.get_conn_params())
    try:
        seed()
        with conn.cursor() as cur:
            cur.execute('DELETE FROM heatmap_densidade_camada WHERE janela_inicio >= %s', (inicio,))
            cur.execute('DELETE FROM dwell_agregado_zona WHERE janela_inicio >= %s', (inicio,))
        conn.commit()
        bw.BatchWriter(FilaAgregados()).gravar_lote([
            {'codigo_camera': 'camera_0', 'janela_inicio': inicio, 'janela_fim': fim,
             'grade': [2, 2], 'celulas': [[1, 1, 5]]},
            {'codigo_zona': 'hall', 'janela_inicio': inicio, 'janela_fim': fim,
             'n_permanencias': 2, 'soma_segundos': 19, 'min_segundos': 7, 'max_segundos': 12},
        ])
    finally:
        conn.close()

    cliente = TestClient(app)
    try:
        inicio_url = '2099-02-01T00:00:00Z'  # '+' vira espaço na query string
        heat = cliente.get(f'/metricas/heatmap?inicio={inicio_url}').json()
        dwell = cliente.get(f'/metricas/dwell?inicio={inicio_url}').json()
        assert any(p['grade_x'] == 1 and p['grade_y'] == 1 and p['contador'] == 5 for p in heat)
        assert any(p['n_permanencias'] == 2 and p['soma_segundos'] == 19 for p in dwell)
    finally:
        conn = bw.psycopg2.connect(**bw.get_conn_params())
        with conn.cursor() as cur:
            cur.execute('DELETE FROM heatmap_densidade_camada WHERE janela_inicio >= %s', (inicio,))
            cur.execute('DELETE FROM dwell_agregado_zona WHERE janela_inicio >= %s', (inicio,))
        conn.commit()
        conn.close()

