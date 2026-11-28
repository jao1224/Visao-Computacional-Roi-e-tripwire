# Fase 6 — Multi-câmera e ingestão RTSP — Verificação

| # | Critério (ROADMAP) | Evidência | Veredito |
|---|---|---|---|
| 1 | Múltiplas câmeras RTSP simultâneas com tracker por câmera | MediaMTX local publicou `rtsp://127.0.0.1:8554/cam0` (webcam 640×480) e `/cam1` (vídeo-amostra 1280×720 em loop); `main.py` abriu os dois como `camera_0`/`camera_1`. Após a janela de teste: 11 janelas de métricas por câmera, 15 células/417 contagens no heatmap da `camera_0` e 162 células/5169 contagens na `camera_1`; `/ws` devolveu as duas zonas na última janela | PASS |
| 2 | Cable-pull e reconexão sem corromper contagens | Publicador de `cam0` foi removido e recriado durante a execução. Log: `[Aviso] camera_0 fora do ar — reconexão em 1.0s` seguido de `[OK] camera_0: rtsp://... — 1 zona(s)`; as duas câmeras terminaram com 11 janelas each. `registrar_queda()` fecha dwells, zera ocupação/entradas/saídas e limpa `track_states` — coberto por `test_queda_fecha_dwell_e_reconcilia` | PASS |
| 3 | Watchdog de staleness com backoff exponencial | `captura.Fonte` detecta queda de leitura e `POS_MSEC` congelado; esperas 1→2→4→8→16→30 s em `test_backoff_exponencial_com_teto`. `test_stream_rtsp_parado_e_detectado` e `test_webcam_com_imagem_estatica_nao_e_stale` cobrem os dois lados. Sem intervenção manual, a câmera voltou a gravar após o cabo ser restaurado | PASS |
| 4 | Latência/frescor por câmera dentro do orçamento, documentada | Benchmark impresso ao encerrar: `camera_0` 697 frames / 7,7 FPS, `camera_1` 714 frames / 7,9 FPS (meta 5 FPS por câmera). Frescor máximo em regime estável: 0,04 s na `camera_1`; o pico de 3,07 s na `camera_0` ocorreu durante o cabo-puxado simulado e foi absorvido pela reconciliação | PASS |

## Privacidade

Varredura recursiva de `/metricas/heatmap`, `/metricas/dwell`, `/metricas/ocupacao`, `/config/cameras`, `/config/zonas`, `/health`, `/docs`, `/openapi.json` e do payload do `/ws`: nenhum `track_id`, `session_id`, `id_rastreio_local`, `embedding` ou campo por-pessoa. O ID do ByteTrack continua apenas em RAM e é descartado na queda; o banco recebe só contadores por célula/janela e soma/n/mín/máx por zona/janela.

## Testes

```
sem banco .... .venv/bin/python -m pytest tests/ -q  -> 91 passed, 24 skipped
com banco .... DB_TESTE=1 DB_HOST=localhost DB_PORT=5433 DB_NAME=hotel_analytics \
               DB_USER=analytics DB_PASSWORD=teste123 .venv/bin/python -m pytest tests/ -q \
                                                     -> 115 passed
```

## Infra da validação

Containers criados somente para o teste: `rtsp-sim-fase6`, `rtsp-pub-webcam-fase6`, `rtsp-pub-video-fase6`. Todos removidos ao final; `pg-analytics-teste`, `mobsf`, `omniroute`, `open-slide-mcp` e `adoring_greider` permaneceram rodando. As imagens `bluenviron/mediamtx` e `jrottenberg/ffmpeg` ficaram em cache para repetir o teste.

## Commits

- `74bb099` — watchdog e backoff por fonte
- `e8e5463` — multi-câmera com reconciliação na queda
- documento de verificação e atualização de planejamento
