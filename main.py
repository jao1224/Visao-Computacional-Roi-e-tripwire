import os
import sys
import time

import cv2
from ultralytics import YOLO

import captura
import rastreio
import overlay
import zona
from persistencia.agregador import JanelaAgregada
from persistencia.batch_writer import BatchWriter
from persistencia.fila import FilaAgregados


def interpretar_fonte(valor):
    """Converte um argumento em índice de webcam, arquivo ou URL RTSP."""
    if valor.isdigit():
        return int(valor)
    if '://' in valor:
        return valor
    if os.path.exists(valor):
        return valor
    print(f'[Erro] Fonte não encontrada: {valor}')
    return None


def resolver_fonte(argumentos):
    """Mantém a API antiga de uma fonte; aceita índice, caminho ou RTSP."""
    if not argumentos:
        return 0
    return interpretar_fonte(argumentos[0])


def resolver_fontes(argumentos):
    """Devolve uma fonte por argumento; sem argumentos, usa a webcam 0."""
    if not argumentos:
        return [0]
    return [fonte for arg in argumentos if (fonte := interpretar_fonte(arg)) is not None]


def resolver_modelo(candidatos):
    """Devolve o primeiro peso existente da lista de candidatos."""
    return next((p for p in candidatos if os.path.exists(p)), None)


class Camera:
    """Estado isolado por câmera: zonas, rastros, janela e métricas de frescor."""

    def __init__(self, fonte, camera_id, janela_segundos):
        self.fonte_original = fonte
        self.camera_id = camera_id
        self.fonte = captura.Fonte(fonte)
        self.zonas = []
        self.estado = {}
        self.track_states = {}
        self.frame_idx = 0
        self.janela = JanelaAgregada(janela_segundos=janela_segundos, camera_id=camera_id)
        self.frames = 0
        self.inicio = time.time()
        self.frescor_max = 0.0

    def abrir(self):
        if not self.fonte.abrir():
            self.fonte.falhar()
            return False
        resolucao = (int(self.fonte.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                     int(self.fonte.cap.get(cv2.CAP_PROP_FRAME_WIDTH)))
        self.zonas = zona.carregar_zonas(self.camera_id, frame_shape=resolucao)
        if not self.estado:
            self.estado = {'dia_atual': None,
                           **{z['id']: {'ocupacao': 0, 'entradas': 0, 'saidas': 0,
                                        'ultima_ocupacao_ts': None, 'pct_area': 0.0}
                              for z in self.zonas}}
        zona.reconciliar_fonte(self.estado, self.track_states)
        print(f'[OK] {self.camera_id}: {self.fonte_original} — {len(self.zonas)} zona(s)')
        return True


def registrar_queda(cam, agora=None):
    """Fecha permanências, zera contagem e descarta rastros ao perder o stream."""
    agora = time.time() if agora is None else agora
    cam.janela.adicionar_dwell(
        zona.fechar_dwells_ativos(cam.track_states, agora, cam.frame_idx))
    zona.reconciliar_fonte(cam.estado, cam.track_states)


def processar_frame(cam, caixas, frame, capture_ts, fila):
    """Atualiza uma câmera por frame; continua sem SQL no hot-loop."""
    for tid, _xyxy, _conf in caixas:
        st = cam.track_states.setdefault(tid, {'ultimo_frame_visto': cam.frame_idx})
        st['ultimo_frame_visto'] = cam.frame_idx

    concluidos = []
    zona.atualizar_ocupacao(caixas, cam.zonas, cam.estado, agora=capture_ts,
                            track_states=cam.track_states, frame_shape=frame.shape,
                            dwell_concluidos=concluidos)
    cam.janela.adicionar_dwell(concluidos)
    cam.janela.adicionar_frame(caixas, frame.shape)
    zona.podar_track_states(cam.track_states, cam.frame_idx)
    cam.frame_idx += 1

    agora_loop = time.time()
    for z in cam.zonas:
        est_z = cam.estado.get(z['id'])
        if isinstance(est_z, dict):
            cam.janela.adicionar(z['id'], est_z.get('ocupacao', 0), est_z.get('pct_area', 0.0))
    if cam.janela.deve_fechar(agora_loop):
        cam.janela.adicionar_dwell(
            zona.fechar_dwells_ativos(cam.track_states, agora_loop, cam.frame_idx))
        for evento in cam.janela.fechar_janela():
            fila.put(evento)

    cam.frames += 1
    cam.frescor_max = max(cam.frescor_max, agora_loop - capture_ts)


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.dirname(base_dir)

    candidatos = [
        os.path.join(base_dir, 'resultados', 'best.pt'),
        os.path.join(base_dir, 'runs', 'detect', 'train_crowdhuman_body', 'weights', 'best.pt'),
        os.path.join(base_dir, 'models', 'best.pt'),
        os.path.join(root_dir, 'models', 'yolo26n.pt'),
        os.path.join(base_dir, 'yolo26n.pt')
    ]
    modelo_path = resolver_modelo(candidatos)
    if not modelo_path:
        print('[Erro] Nenhum modelo encontrado.')
        return
    print(f'[OK] Modelo: {modelo_path}')
    if os.path.basename(modelo_path) != 'best.pt':
        print('[Aviso] Usando pesos base — detecção restrita a classe 0 (corpo)')

    fontes = resolver_fontes(sys.argv[1:])
    if not fontes:
        return
    janela_segundos = int(os.getenv('DB_JANELA_SEGUNDOS', '60'))
    cameras = [Camera(fonte, f'camera_{i}', janela_segundos)
               for i, fonte in enumerate(fontes)]
    for cam in cameras:
        if not cam.abrir():
            print(f'[Aviso] {cam.camera_id} indisponível — tentando de novo com backoff')

    model = rastreio.carregar_modelo(modelo_path)

    fila = FilaAgregados()
    writer = BatchWriter(fila)
    writer.start()

    target_fps = 5
    frame_duration = 1.0 / target_fps
    print('[OK] Pressione q para sair.')

    try:
        while True:
            loop_start = time.time()
            processou = False
            for cam in cameras:
                if cam.fonte.cap is None:
                    if not cam.fonte.pode_tentar():
                        continue
                    if not cam.abrir():
                        continue
                dados = cam.fonte.ler()
                if dados is None:
                    print(f'[Aviso] {cam.camera_id} fora do ar — reconexão em '
                          f'{cam.fonte.proxima_tentativa - time.time():.1f}s')
                    registrar_queda(cam)
                    continue

                frame, capture_ts = dados
                result = rastreio.rastrear(model, frame)
                caixas = rastreio.extrair_caixas(result)
                processar_frame(cam, caixas, frame, capture_ts, fila)

                overlay.desenhar_rois(frame, cam.zonas, caixas=caixas, estado=cam.estado)
                overlay.desenhar_caixas(frame, caixas, zonas=cam.zonas)
                overlay.desenhar_contadores(frame, cam.estado)
                ocupacao_total = sum(d.get('ocupacao', 0) for k, d in cam.estado.items()
                                     if isinstance(d, dict))
                fps = cam.frames / max(0.001, time.time() - cam.inicio)
                overlay.desenhar_hud(frame, fps, ocupacao_total)
                cv2.imshow(cam.camera_id, frame)
                processou = True

            elapsed = time.time() - loop_start
            orcamento = frame_duration / max(1, len(cameras))
            delay_ms = max(1, int((orcamento - elapsed) * 1000))
            if cv2.waitKey(delay_ms) & 0xFF == ord('q'):
                break
            if not processou:
                time.sleep(0.2)
    finally:
        for cam in cameras:
            cam.janela.adicionar_dwell(
                zona.fechar_dwells_ativos(cam.track_states, time.time(), cam.frame_idx))
            for evento in cam.janela.fechar_janela():
                fila.put(evento)
            duracao = max(0.001, time.time() - cam.inicio)
            print(f'[OK] {cam.camera_id}: {cam.frames} frame(s), '
                  f'{cam.frames / duracao:.1f} FPS, frescor máx {cam.frescor_max:.2f}s')
            cam.fonte.fechar()
        cv2.destroyAllWindows()
        writer.parar()
        writer.join(timeout=5)
        print('[OK] Encerrado.')


if __name__ == "__main__":
    main()
