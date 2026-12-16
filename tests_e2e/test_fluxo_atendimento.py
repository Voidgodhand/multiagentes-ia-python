"""T072 — Testes ponta a ponta contra o ambiente `docker compose` em execução.

Pré-requisito (sem custo, LLM simulado):
    $env:LLM_MODE="fake"; docker compose up -d --build
    uv run pytest tests_e2e -m e2e
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from typing import Any

import httpx
import pytest

ORQ = os.getenv("E2E_ORQUESTRADOR_URL", "http://localhost:8000")
SEG = os.getenv("E2E_SEGURANCA_URL", "http://localhost:8001")
COM = os.getenv("E2E_COMERCIAL_URL", "http://localhost:8002")
SERVICOS = {"orquestrador": ORQ, "especialista-seguranca": SEG, "especialista-comercial": COM}

pytestmark = pytest.mark.e2e


def _ambiente_no_ar() -> bool:
    try:
        return httpx.get(f"{ORQ}/health", timeout=2).status_code == 200
    except httpx.HTTPError:
        return False


@pytest.fixture(scope="module", autouse=True)
def _exige_ambiente() -> None:
    if not _ambiente_no_ar():
        pytest.skip("ambiente docker compose não está em execução")


def _atender(nome: str, pergunta: str) -> tuple[httpx.Response, dict[str, Any]]:
    r = httpx.post(
        f"{ORQ}/api/v1/atendimentos",
        json={"nome_usuario": nome, "pergunta": pergunta},
        timeout=60,
    )
    return r, r.json()


@pytest.mark.parametrize("nome,url", list(SERVICOS.items()))
def test_health_swagger_e_openapi(nome: str, url: str) -> None:
    assert httpx.get(f"{url}/health", timeout=5).json()["status"] in ("ok", "degradado")
    assert httpx.get(f"{url}/docs", timeout=5).status_code == 200
    assert httpx.get(f"{url}/openapi.json", timeout=5).status_code == 200
    card = httpx.get(f"{url}/.well-known/agent-card.json", timeout=5).json()
    assert card["skills"]


def test_v1_suporte() -> None:
    r, corpo = _atender("Maria", "Como abro um chamado de suporte?")
    assert r.status_code == 200
    assert corpo["categorias"] == ["suporte_geral"]
    assert corpo["agentes_responsaveis"][0]["id"] == "orquestrador"
    assert corpo["status"] == "sucesso"


def test_v4_seguranca() -> None:
    _, corpo = _atender("Carlos", "Como vocês protegem as senhas dos usuários?")
    assert "seguranca" in corpo["categorias"]
    assert "especialista-seguranca" in [a["id"] for a in corpo["agentes_responsaveis"]]


def test_v6_comercial() -> None:
    _, corpo = _atender("João", "Quanto custa licenciar o software de gestão?")
    assert "comercial" in corpo["categorias"]
    assert "especialista-comercial" in [a["id"] for a in corpo["agentes_responsaveis"]]


def test_v7_multidominio() -> None:
    _, corpo = _atender("Ana", "Quanto custa o plano com 2FA e como ele protege meus dados?")
    ids = {a["id"] for a in corpo["agentes_responsaveis"]}
    assert ids == {"especialista-seguranca", "especialista-comercial"}
    assert corpo["status"] == "sucesso"


@pytest.mark.skipif(shutil.which("docker") is None, reason="docker CLI indisponível")
def test_correlation_id_nos_logs_dos_dois_servicos() -> None:
    r, corpo = _atender("Carlos", "Como vocês protegem as senhas dos usuários?")
    cid = corpo["correlation_id"]
    assert r.headers["X-Correlation-ID"] == cid
    time.sleep(1)
    logs = subprocess.run(
        ["docker", "compose", "logs", "--no-color", "orquestrador", "especialista-seguranca"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    ).stdout
    linhas = [linha for linha in logs.splitlines() if cid in linha]
    assert any(linha.startswith("orquestrador") for linha in linhas)
    assert any(linha.startswith("especialista-seguranca") for linha in linhas)
