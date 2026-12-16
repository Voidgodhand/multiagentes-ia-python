"""Contrato do Agent Card (A2A v1.0) do especialista."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient


def test_agent_card_publicado(client: TestClient, card_contrato: dict[str, Any]) -> None:
    r = client.get("/.well-known/agent-card.json")
    assert r.status_code == 200
    card = r.json()
    for campo in ("name", "description", "version"):
        assert card[campo], campo
    interface = card["supportedInterfaces"][0]
    assert interface["protocolBinding"] == "JSONRPC"
    assert interface["protocolVersion"] == "1.0"
    assert interface["url"] == "http://especialista.test/a2a"
    assert card["capabilities"].get("streaming", False) is False
    assert card["capabilities"].get("pushNotifications", False) is False
    assert card["defaultInputModes"] == card_contrato["defaultInputModes"]
    assert card["defaultOutputModes"] == card_contrato["defaultOutputModes"]


def test_skills_equivalentes_ao_contrato(client: TestClient, card_contrato: dict[str, Any]) -> None:
    card = client.get("/.well-known/agent-card.json").json()
    assert card["name"] == card_contrato["name"]
    assert len(card["skills"]) >= 1
    for skill in card["skills"]:
        assert skill["id"] and skill["name"] and skill["description"]
        assert len(skill["tags"]) >= 1
        assert len(skill["examples"]) >= 2
    assert [s["id"] for s in card["skills"]] == [s["id"] for s in card_contrato["skills"]]
