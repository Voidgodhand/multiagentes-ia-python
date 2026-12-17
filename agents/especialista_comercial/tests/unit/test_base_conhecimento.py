"""Garante que o catálogo comercial local chega ao LLM."""

from fastapi.testclient import TestClient


def test_especialista_carrega_base_comercial(client: TestClient) -> None:
    prompt = client.app.state.servico.prompt

    assert "Nova Gestão (ERP)" in prompt.texto
    assert "R$ 990/mês" in prompt.texto
    assert "sempre tente" in prompt.texto
    assert prompt.versao == "1.1.0+kb-1.0.0"
