"""docker-compose e Dockerfile: ambiente reproduzível com 1 comando."""

import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCKERFILE = RAIZ / "Dockerfile"
COMPOSE = RAIZ / "docker-compose.yml"
ENV_EXAMPLE = RAIZ / ".env.example"


def test_dockerfile_existe():
    assert DOCKERFILE.exists()


def test_docker_compose_existe():
    assert COMPOSE.exists()


def test_dockerfile_nao_copia_venv_nem_modelos():
    conteudo = DOCKERFILE.read_text(encoding="utf-8")
    assert ".venv" not in conteudo, "não copiar .venv para a imagem"
    assert ".pt" not in conteudo, "não copiar pesos YOLO"


def test_compose_nao_hardcoda_senha():
    conteudo = COMPOSE.read_text(encoding="utf-8")
    # senha virá de variável de ambiente, nunca literal
    literal = re.search(r"POSTGRES_PASSWORD:\s*['\"]?[A-Za-z0-9_]{3,}", conteudo.replace("${POSTGRES_PASSWORD", ""))
    assert literal is None, f"senha literal encontrada: {literal.group(0) if literal else ''}"
    assert "POSTGRES_PASSWORD: ${POSTGRES_PASSWORD" in conteudo


def test_compose_sobe_postgres_e_api():
    conteudo = COMPOSE.read_text(encoding="utf-8")
    assert "postgres:16" in conteudo
    assert "8000:8000" in conteudo, "API exposta na 8000"
    assert "service_healthy" in conteudo, "API espera Postgres saudável"
    assert "schema.sql" in conteudo, "schema aplicado na inicialização"


def test_env_example_existe():
    assert ENV_EXAMPLE.exists()
    conteudo = ENV_EXAMPLE.read_text(encoding="utf-8")
    assert "POSTGRES_PASSWORD=" in conteudo
