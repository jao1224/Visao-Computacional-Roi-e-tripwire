# 05-03 — Dockerfile, docker-compose e .env.example

**Status:** implementado
**Data:** 2026-11-27

## Entregas
- `Dockerfile` — python:3.12-slim, sem .venv nem pesos YOLO, expõe porta 8000
- `docker-compose.yml` — postgres:16-alpine + api, senha via variável de ambiente obrigatória, schema aplicado na inicialização, healthcheck antes de subir a api
- `.env.example` — template com POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD
- `tests/test_docker_compose.py` — Dockerfile e compose existem, sem .venv nem senha hardcoded, postgres:16 e porta 8000 presentes, schema.sql montado

## Desvios do plano
- Nenhum.

## Verificação
- 62 passed, 18 skipped (6 novos de docker/compose)
