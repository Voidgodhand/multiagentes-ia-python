"""T080 — Latência com a OpenAI real (SC-001 p95 ≤ 10 s geral; SC-002 p95 ≤ 20 s delegada).

uv run pytest tests_e2e/eval/test_latencia.py -m live -s
"""

from __future__ import annotations

import os
import statistics
import time

import httpx
import pytest

ORQ = os.getenv("E2E_ORQUESTRADOR_URL", "http://localhost:8000")
REPETICOES = int(os.getenv("E2E_REPETICOES", "5"))

pytestmark = pytest.mark.live


def _p95(amostras: list[float]) -> float:
    if len(amostras) < 2:
        return amostras[0]
    return statistics.quantiles(amostras, n=20, method="inclusive")[18]


@pytest.mark.parametrize(
    "pergunta,limite",
    [
        ("Como abro um chamado de suporte?", 10.0),
        ("Como vocês protegem as senhas dos usuários?", 20.0),
        ("Quanto custa licenciar o software de gestão?", 20.0),
    ],
)
def test_latencia_p95(pergunta: str, limite: float) -> None:
    tempos: list[float] = []
    with httpx.Client(timeout=60) as http:
        for _ in range(REPETICOES):
            inicio = time.perf_counter()
            r = http.post(
                f"{ORQ}/api/v1/atendimentos",
                json={"nome_usuario": "Avaliador", "pergunta": pergunta},
            )
            tempos.append(time.perf_counter() - inicio)
            assert r.status_code == 200
    p95 = _p95(tempos)
    print(f"\n{pergunta!r}: p95={p95:.1f}s (limite {limite:.0f}s)")
    assert p95 <= limite
