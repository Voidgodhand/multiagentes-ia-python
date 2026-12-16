"""T023 — regras do serviço de atendimento (montagem da resposta e status)."""

from __future__ import annotations

from datetime import UTC
from typing import Any

from agentes_common.llm import FakeLLMClient

URL = "/api/v1/atendimentos"


def test_llm_indisponivel_retorna_erro_estruturado(criar_ambiente: Any) -> None:
    amb = criar_ambiente(offline={"seg", "com"}, llm=FakeLLMClient(falhar=True))
    r = amb.client.post(URL, json={"nome_usuario": "Lia", "pergunta": "Como abro um chamado?"})
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["status"] == "erro"
    assert "Lia" in corpo["resposta"]
    assert corpo["avisos"]
    assert corpo["categorias"] == ["suporte_geral"]  # fallback do roteador


def test_campos_de_tempo(ambiente_sem_especialistas: Any) -> None:
    from datetime import datetime

    r = ambiente_sem_especialistas.client.post(
        URL, json={"nome_usuario": "Lia", "pergunta": "Como abro um chamado?"}
    )
    corpo = r.json()
    criado = datetime.fromisoformat(corpo["criado_em"])
    assert criado.tzinfo is not None
    assert criado.utcoffset() == UTC.utcoffset(None)
    assert corpo["duracao_ms"] >= 0


def test_roteador_descarta_ids_desconhecidos(criar_ambiente: Any) -> None:
    def responder(instrucoes: str, entrada: str, schema: Any) -> Any:
        if schema is not None and "especialistas" in schema.model_fields:
            return {
                "categorias": ["suporte_geral"],
                "especialistas": ["agente-inexistente"],
                "justificativa": "x",
            }
        return {"resposta": "Olá, Lia!", "proximos_passos": []}

    amb = criar_ambiente(llm=FakeLLMClient(responder=responder))
    corpo = amb.client.post(
        URL, json={"nome_usuario": "Lia", "pergunta": "Como abro um chamado?"}
    ).json()
    assert corpo["status"] == "sucesso"
    assert [a["id"] for a in corpo["agentes_responsaveis"]] == ["orquestrador"]
    assert amb.seg.requisicoes == [] and amb.com.requisicoes == []


def test_prompt_do_roteador_recebe_skills_dos_cards(ambiente: Any) -> None:
    ambiente.client.post(URL, json={"nome_usuario": "Lia", "pergunta": "Como abro um chamado?"})
    instrucoes_roteador = ambiente.llm.chamadas[0][0]
    assert "especialista-seguranca" in instrucoes_roteador
    assert "protecao-de-dados" in instrucoes_roteador
    assert "planos-e-precos" in instrucoes_roteador
