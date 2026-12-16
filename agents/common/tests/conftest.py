"""Isola os testes de variáveis de ambiente da máquina (ex.: OPENAI_API_KEY global)."""

import pytest


@pytest.fixture(autouse=True)
def _ambiente_limpo(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("OPENAI_API_KEY", "OPENAI_APIKEY", "LLM_MODE", "SPECIALIST_URLS"):
        monkeypatch.delenv(var, raising=False)
