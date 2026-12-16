"""Fixtures do orquestrador: app com FakeLLM e especialistas A2A simulados via respx."""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from agentes_common.llm import FakeLLMClient
from orquestrador.config import SettingsOrquestrador
from orquestrador.main import criar_app

RAIZ = Path(__file__).resolve().parents[3]
CONTRATOS = RAIZ / "specs" / "001-atendimento-multiagentes-a2a" / "contracts"

URL_SEG = "http://seg.test"
URL_COM = "http://com.test"


@pytest.fixture(autouse=True)
def _ambiente_limpo(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("OPENAI_API_KEY", "OPENAI_APIKEY", "LLM_MODE", "SPECIALIST_URLS"):
        monkeypatch.delenv(var, raising=False)


def card_do_contrato(arquivo: str, url_base: str) -> dict[str, Any]:
    card: dict[str, Any] = json.loads((CONTRATOS / arquivo).read_text(encoding="utf-8"))
    card["supportedInterfaces"][0]["url"] = f"{url_base}/a2a"
    return card


def task_concluida(
    request: httpx.Request,
    agente: str,
    resposta: str,
    proximos: list[str] | None = None,
    dentro: bool = True,
    estado: str = "TASK_STATE_COMPLETED",
) -> httpx.Response:
    corpo = json.loads(request.content)
    msg = corpo["params"]["message"]
    task: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "contextId": msg.get("contextId", ""),
        "status": {"state": estado},
    }
    if estado == "TASK_STATE_COMPLETED":
        task["artifacts"] = [
            {
                "artifactId": "resposta",
                "parts": [
                    {"text": resposta},
                    {
                        "data": {
                            "agente": agente,
                            "resposta": resposta,
                            "proximos_passos": proximos or [],
                            "dentro_do_dominio": dentro,
                        },
                        "mediaType": "application/json",
                    },
                ],
            }
        ]
    return httpx.Response(200, json={"jsonrpc": "2.0", "id": corpo["id"], "result": {"task": task}})


@dataclass
class EspecialistaSimulado:
    """Controla o comportamento de um especialista simulado."""

    agente: str
    resposta: str
    proximos: list[str] = field(default_factory=lambda: ["Próximo passo do especialista."])
    dentro: bool = True
    modo: str = "ok"  # ok | timeout | erro_rpc | failed | offline
    requisicoes: list[httpx.Request] = field(default_factory=list)

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requisicoes.append(request)
        if self.modo in ("timeout", "offline"):
            raise httpx.ReadTimeout("timeout simulado", request=request)
        if self.modo == "erro_rpc":
            corpo = json.loads(request.content)
            return httpx.Response(
                200,
                json={
                    "jsonrpc": "2.0",
                    "id": corpo["id"],
                    "error": {"code": -32602, "message": "Invalid params"},
                },
            )
        if self.modo == "failed":
            return task_concluida(request, self.agente, "", estado="TASK_STATE_FAILED")
        return task_concluida(request, self.agente, self.resposta, self.proximos, self.dentro)


@dataclass
class Ambiente:
    client: TestClient
    llm: FakeLLMClient
    seg: EspecialistaSimulado
    com: EspecialistaSimulado
    cards_offline: set[str]


def _settings(**kw: Any) -> SettingsOrquestrador:
    base: dict[str, Any] = {
        "_env_file": None,
        "llm_mode": "fake",
        "specialist_urls": f"especialista-seguranca={URL_SEG},especialista-comercial={URL_COM}",
        "specialist_timeout_seconds": 2,
        "agent_card_retry_seconds": 0,
        "agent_public_url": "http://orquestrador.test",
    }
    base.update(kw)
    return SettingsOrquestrador(**base)


@pytest.fixture
def criar_ambiente() -> Iterator[Callable[..., Ambiente]]:
    """Fábrica: `criar_ambiente(offline={'seg'}, llm=FakeLLMClient(...))`."""
    abertos: list[TestClient] = []
    with respx.mock(assert_all_called=False, assert_all_mocked=True) as mock:

        def _fabrica(
            offline: set[str] | None = None, llm: FakeLLMClient | None = None, **kw: Any
        ) -> Ambiente:
            cards_offline = set(offline or set())
            seg = EspecialistaSimulado(
                "especialista-seguranca", "Olá! As senhas são armazenadas com hash e salt."
            )
            com = EspecialistaSimulado(
                "especialista-comercial", "Olá! O plano Profissional custa a partir de R$ 990/mês."
            )

            def card_handler(nome: str, arquivo: str, url: str) -> Callable[..., httpx.Response]:
                def _h(request: httpx.Request) -> httpx.Response:
                    if nome in cards_offline:
                        raise httpx.ConnectError("offline", request=request)
                    return httpx.Response(200, json=card_do_contrato(arquivo, url))

                return _h

            mock.get(f"{URL_SEG}/.well-known/agent-card.json").mock(
                side_effect=card_handler("seg", "agent-card-seguranca.json", URL_SEG)
            )
            mock.get(f"{URL_COM}/.well-known/agent-card.json").mock(
                side_effect=card_handler("com", "agent-card-comercial.json", URL_COM)
            )
            mock.post(f"{URL_SEG}/a2a").mock(side_effect=seg.handler)
            mock.post(f"{URL_COM}/a2a").mock(side_effect=com.handler)
            fake = llm or FakeLLMClient()
            client = TestClient(criar_app(_settings(**kw), llm=fake), raise_server_exceptions=False)
            client.__enter__()
            abertos.append(client)
            return Ambiente(client, fake, seg, com, cards_offline)

        yield _fabrica
        for c in abertos:
            c.__exit__(None, None, None)


@pytest.fixture
def ambiente(criar_ambiente: Callable[..., Ambiente]) -> Ambiente:
    return criar_ambiente()


@pytest.fixture
def ambiente_sem_especialistas(criar_ambiente: Callable[..., Ambiente]) -> Ambiente:
    return criar_ambiente(offline={"seg", "com"})
