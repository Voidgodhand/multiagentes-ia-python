"""T053 — US3: delegação comercial e perguntas de múltiplos domínios (V6–V9)."""

from __future__ import annotations

from typing import Any

URL = "/api/v1/atendimentos"
COMERCIAL = {"nome_usuario": "João", "pergunta": "Quanto custa licenciar o software de gestão?"}
MULTI = {
    "nome_usuario": "Ana",
    "pergunta": "Quanto custa o plano com 2FA e como ele protege meus dados?",
}


def _consolidacoes(amb: Any) -> int:
    return sum(1 for instr, _, _ in amb.llm.chamadas if "Consolide as contribuições" in instr)


def test_v6_comercial(ambiente: Any) -> None:
    corpo = ambiente.client.post(URL, json=COMERCIAL).json()
    assert corpo["status"] == "sucesso"
    assert corpo["categorias"] == ["comercial"]
    assert [a["id"] for a in corpo["agentes_responsaveis"]] == ["especialista-comercial"]
    assert corpo["proximos_passos"]
    assert ambiente.seg.requisicoes == []


def test_v7_multidominio_consolida(ambiente: Any) -> None:
    corpo = ambiente.client.post(URL, json=MULTI).json()
    assert corpo["status"] == "sucesso"
    assert set(corpo["categorias"]) == {"seguranca", "comercial"}
    assert {a["id"] for a in corpo["agentes_responsaveis"]} == {
        "especialista-seguranca",
        "especialista-comercial",
    }
    assert len(ambiente.seg.requisicoes) == 1
    assert len(ambiente.com.requisicoes) == 1
    assert _consolidacoes(ambiente) == 1
    assert "Ana" in corpo["resposta"]


def test_v8_comercial_indisponivel(ambiente: Any) -> None:
    ambiente.com.modo = "offline"
    corpo = ambiente.client.post(URL, json=COMERCIAL).json()
    assert corpo["status"] == "erro"
    assert "Especialista Comercial indisponível no momento." in corpo["avisos"]


def test_v9_multidominio_parcial(ambiente: Any) -> None:
    ambiente.com.modo = "offline"
    corpo = ambiente.client.post(URL, json=MULTI).json()
    assert corpo["status"] == "parcial"
    assert [a["id"] for a in corpo["agentes_responsaveis"]] == ["especialista-seguranca"]
    assert "Especialista Comercial indisponível no momento." in corpo["avisos"]
    assert _consolidacoes(ambiente) == 0


def test_multidominio_com_card_comercial_offline(criar_ambiente: Any) -> None:
    amb = criar_ambiente(offline={"com"})
    corpo = amb.client.post(URL, json=MULTI).json()
    assert corpo["status"] == "parcial"
    assert [a["id"] for a in corpo["agentes_responsaveis"]] == ["especialista-seguranca"]
