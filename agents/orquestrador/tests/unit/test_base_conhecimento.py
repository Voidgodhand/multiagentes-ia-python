"""Garante que as orientações locais de suporte chegam ao LLM."""

from fastapi.testclient import TestClient

from agentes_common.llm import FakeLLMClient
from orquestrador.config import SettingsOrquestrador
from orquestrador.main import criar_app


def test_orquestrador_carrega_base_de_suporte() -> None:
    settings = SettingsOrquestrador(
        _env_file=None,
        llm_mode="fake",
        specialist_urls="",
    )
    with TestClient(criar_app(settings, llm=FakeLLMClient())) as client:
        prompt = client.app.state.servico.prompt_suporte

    assert "Portal para abrir e acompanhar chamados" in prompt.texto
    assert "sempre tente ajudar" in prompt.texto
    assert prompt.versao == "1.1.0+kb-1.0.0"
