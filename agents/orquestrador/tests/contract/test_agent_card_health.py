"""T067 — Agent Card do orquestrador e /health com dependências."""

from __future__ import annotations

from typing import Any


def test_agent_card_orquestrador(ambiente: Any) -> None:
    card = ambiente.client.get("/.well-known/agent-card.json").json()
    assert card["name"] == "Orquestrador de Atendimento"
    assert card["supportedInterfaces"][0]["url"] == "http://orquestrador.test/a2a"
    assert card["supportedInterfaces"][0]["protocolVersion"] == "1.0"
    assert [s["id"] for s in card["skills"]] == ["atendimento-suporte"]


def test_health_ok(ambiente: Any) -> None:
    corpo = ambiente.client.get("/health").json()
    assert corpo["status"] == "ok"
    assert corpo["agente"] == "orquestrador"
    assert corpo["dependencias"] == {
        "especialista-seguranca": "ok",
        "especialista-comercial": "ok",
    }


def test_health_degradado(criar_ambiente: Any) -> None:
    amb = criar_ambiente(offline={"com"})
    corpo = amb.client.get("/health").json()
    assert corpo["status"] == "degradado"
    assert corpo["dependencias"]["especialista-comercial"] == "indisponivel"


def test_orquestrador_atende_via_a2a(ambiente: Any) -> None:
    payload = {
        "jsonrpc": "2.0",
        "id": "1",
        "method": "SendMessage",
        "params": {
            "message": {
                "role": "ROLE_USER",
                "messageId": "m-1",
                "parts": [{"text": "Como abro um chamado?"}],
                "metadata": {"nomeUsuario": "Rui"},
            }
        },
    }
    r = ambiente.client.post("/a2a", json=payload, headers={"A2A-Version": "1.0"})
    task = r.json()["result"]["task"]
    assert task["status"]["state"] == "TASK_STATE_COMPLETED"
    dados = next(p["data"] for p in task["artifacts"][0]["parts"] if "data" in p)
    assert "Rui" in dados["resposta"]
