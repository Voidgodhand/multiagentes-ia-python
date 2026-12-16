"""Fixtures do especialista: app com FakeLLM."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from agentes_common.llm import FakeLLMClient
from especialista_comercial.config import AGENTE_ID, SettingsEspecialista
from especialista_comercial.main import criar_app

CONTRATOS = (
    Path(__file__).resolve().parents[3] / "specs" / "001-atendimento-multiagentes-a2a" / "contracts"
)
ARQUIVO_CARD = "agent-card-comercial.json"
PERGUNTA_DOMINIO = "Quanto custa licenciar o software de gestão?"


@pytest.fixture(autouse=True)
def _ambiente_limpo(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("OPENAI_API_KEY", "OPENAI_APIKEY", "LLM_MODE"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def card_contrato() -> dict[str, Any]:
    dados: dict[str, Any] = json.loads((CONTRATOS / ARQUIVO_CARD).read_text(encoding="utf-8"))
    return dados


@pytest.fixture
def agente_id() -> str:
    return AGENTE_ID


@pytest.fixture
def pergunta_dominio() -> str:
    return PERGUNTA_DOMINIO


def _cliente(llm: FakeLLMClient) -> TestClient:
    settings = SettingsEspecialista(
        _env_file=None, llm_mode="fake", agent_public_url="http://especialista.test"
    )
    return TestClient(criar_app(settings, llm=llm), raise_server_exceptions=False)


@pytest.fixture
def fake_llm() -> FakeLLMClient:
    return FakeLLMClient()


@pytest.fixture
def client(fake_llm: FakeLLMClient) -> Iterator[TestClient]:
    with _cliente(fake_llm) as c:
        yield c


@pytest.fixture
def client_llm_falhando() -> Iterator[TestClient]:
    with _cliente(FakeLLMClient(falhar=True)) as c:
        yield c


def send_message(texto: str, nome: str = "Carlos", ident: str = "req-1") -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": ident,
        "method": "SendMessage",
        "params": {
            "message": {
                "role": "ROLE_USER",
                "messageId": "b3c1d2e4-7f80-4a9b-8c1d-2e3f4a5b6c7d",
                "contextId": "6f1c1c0e-9f3a-4b8e-9a52-2a3f4a1d7c11",
                "parts": [{"text": texto}],
                "metadata": {
                    "correlationId": "6f1c1c0e-9f3a-4b8e-9a52-2a3f4a1d7c11",
                    "nomeUsuario": nome,
                    "categoria": "teste",
                },
            },
            "configuration": {"acceptedOutputModes": ["text/plain", "application/json"]},
        },
    }


@pytest.fixture
def payload_send_message() -> Any:
    return send_message
