"""T079 — Avaliação de roteamento com a OpenAI real (SC-003: acurácia ≥ 90%).

Executar com o ambiente no ar em LLM_MODE=openai:
    uv run pytest tests_e2e/eval -m live -s
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import httpx
import pytest

ORQ = os.getenv("E2E_ORQUESTRADOR_URL", "http://localhost:8000")
DATASET = Path(__file__).with_name("routing_dataset.jsonl")
LIMIAR = 0.90

pytestmark = pytest.mark.live


def test_acuracia_de_roteamento() -> None:
    casos = [
        json.loads(linha) for linha in DATASET.read_text(encoding="utf-8").splitlines() if linha
    ]
    acertos = 0
    erros: list[str] = []
    with httpx.Client(timeout=90) as http:
        for caso in casos:
            corpo = http.post(
                f"{ORQ}/api/v1/atendimentos",
                json={"nome_usuario": "Avaliador", "pergunta": caso["pergunta"]},
            ).json()
            obtido = sorted(corpo["categorias"])
            esperado = sorted(caso["categorias"])
            if obtido == esperado:
                acertos += 1
            else:
                erros.append(f"{caso['pergunta']!r}: esperado {esperado}, obtido {obtido}")
    acuracia = acertos / len(casos)
    print(f"\nAcurácia de roteamento: {acertos}/{len(casos)} = {acuracia:.0%}")
    for e in erros:
        print("  ✗", e)
    assert acuracia >= LIMIAR
