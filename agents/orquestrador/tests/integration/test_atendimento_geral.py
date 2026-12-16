"""T022 — US1: atendimento geral sem especialistas (quickstart V1–V3)."""

from __future__ import annotations

from typing import Any

import pytest

URL = "/api/v1/atendimentos"


def test_v1_suporte_geral(ambiente_sem_especialistas: Any) -> None:
    r = ambiente_sem_especialistas.client.post(
        URL, json={"nome_usuario": "Maria", "pergunta": "Como abro um chamado de suporte?"}
    )
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["status"] == "sucesso"
    assert corpo["categorias"] == ["suporte_geral"]
    assert [a["id"] for a in corpo["agentes_responsaveis"]] == ["orquestrador"]
    assert "Maria" in corpo["resposta"]
    assert corpo["nome_usuario"] == "Maria"
    assert corpo["pergunta"] == "Como abro um chamado de suporte?"
    assert corpo["correlation_id"] == r.headers["X-Correlation-ID"]
    assert corpo["duracao_ms"] >= 0


@pytest.mark.parametrize(
    "payload",
    [
        {"nome_usuario": "Maria"},
        {"pergunta": "oi"},
        {"nome_usuario": "   ", "pergunta": "oi"},
        {"nome_usuario": "x" * 101, "pergunta": "oi"},
        {"nome_usuario": "Maria", "pergunta": "y" * 2001},
        {"nome_usuario": "Maria", "pergunta": "oi", "extra": 1},
        {"nome_usuario": "Ma\x00ria", "pergunta": "oi"},
    ],
)
def test_v2_validacao(ambiente_sem_especialistas: Any, payload: dict[str, Any]) -> None:
    r = ambiente_sem_especialistas.client.post(URL, json=payload)
    assert r.status_code == 422
    assert r.json()["erro"]["codigo"] == "VALIDATION_ERROR"
    assert ambiente_sem_especialistas.llm.chamadas == []  # IA não acionada


def test_v3_fora_de_escopo(ambiente_sem_especialistas: Any) -> None:
    r = ambiente_sem_especialistas.client.post(
        URL, json={"nome_usuario": "Pedro", "pergunta": "Me passa uma receita de bolo"}
    )
    corpo = r.json()
    assert corpo["categorias"] == ["fora_de_escopo"]
    assert corpo["agentes_responsaveis"][0]["id"] == "orquestrador"
    assert "TechNova" in corpo["resposta"]


def test_correlation_id_reaproveitado(ambiente_sem_especialistas: Any) -> None:
    r = ambiente_sem_especialistas.client.post(
        URL,
        json={"nome_usuario": "Maria", "pergunta": "Qual o horário de atendimento?"},
        headers={"X-Correlation-ID": "6f1c1c0e-9f3a-4b8e-9a52-2a3f4a1d7c11"},
    )
    assert r.json()["correlation_id"] == "6f1c1c0e-9f3a-4b8e-9a52-2a3f4a1d7c11"


def test_payload_muito_grande(ambiente_sem_especialistas: Any) -> None:
    r = ambiente_sem_especialistas.client.post(
        URL, json={"nome_usuario": "Maria", "pergunta": "a" * 20000}
    )
    assert r.status_code == 413
    assert r.json()["erro"]["codigo"] == "PAYLOAD_TOO_LARGE"
