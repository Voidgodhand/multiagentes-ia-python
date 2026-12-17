"""Garante que as orientações locais de segurança chegam ao LLM."""

from fastapi.testclient import TestClient


def test_especialista_carrega_base_de_seguranca(client: TestClient) -> None:
    prompt = client.app.state.servico.prompt

    assert "NIST SP 800-63B-4" in prompt.texto
    assert "políticas e os controles atribuídos à TechNova" in prompt.texto
    assert "sempre tente oferecer uma resposta útil e defensiva" in prompt.texto
    assert prompt.versao == "1.1.0+kb-1.0.0"
