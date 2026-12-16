"""Contrato REST do especialista (contracts/specialist-openapi.yaml)."""

from __future__ import annotations

from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient


@pytest.fixture
def contrato(card_contrato: Any) -> dict[str, Any]:
    from pathlib import Path

    caminho = (
        Path(__file__).resolve().parents[4]
        / "specs/001-atendimento-multiagentes-a2a/contracts/specialist-openapi.yaml"
    )
    dados: dict[str, Any] = yaml.safe_load(caminho.read_text(encoding="utf-8"))
    return dados


def test_paths_do_contrato(client: TestClient, contrato: dict[str, Any]) -> None:
    gerado = client.get("/openapi.json").json()
    for path, ops in contrato["paths"].items():
        assert path in gerado["paths"], path
        for metodo in ops:
            assert metodo in gerado["paths"][path], f"{metodo} {path}"


def test_schemas(client: TestClient, contrato: dict[str, Any]) -> None:
    gerado = client.get("/openapi.json").json()["components"]["schemas"]
    for nome in ("PerguntaEspecialista", "RespostaEspecialista"):
        esperado = contrato["components"]["schemas"][nome]
        assert set(esperado["required"]) <= set(gerado[nome]["required"]), nome
        assert set(esperado["properties"]) <= set(gerado[nome]["properties"]), nome


def test_perguntas_200(client: TestClient, agente_id: str, pergunta_dominio: str) -> None:
    r = client.post(
        "/api/v1/perguntas", json={"nome_usuario": "Carlos", "pergunta": pergunta_dominio}
    )
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["agente"] == agente_id
    assert corpo["dentro_do_dominio"] is True


def test_perguntas_422(client: TestClient) -> None:
    r = client.post("/api/v1/perguntas", json={"nome_usuario": "Carlos"})
    assert r.status_code == 422
    assert r.json()["erro"]["codigo"] == "VALIDATION_ERROR"


def test_perguntas_503(client_llm_falhando: TestClient) -> None:
    r = client_llm_falhando.post("/api/v1/perguntas", json={"nome_usuario": "C", "pergunta": "x"})
    assert r.status_code == 503
    assert r.json()["erro"]["codigo"] == "LLM_UNAVAILABLE"


def test_health(client: TestClient, agente_id: str) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["agente"] == agente_id
