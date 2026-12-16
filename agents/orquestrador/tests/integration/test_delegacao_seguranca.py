"""T036 — US2: delegação ao especialista de segurança via A2A (respx)."""

from __future__ import annotations

import json
from typing import Any

URL = "/api/v1/atendimentos"
PERGUNTA = {"nome_usuario": "Carlos", "pergunta": "Como vocês protegem as senhas dos usuários?"}


def test_v4_delega_para_seguranca(ambiente: Any) -> None:
    r = ambiente.client.post(URL, json=PERGUNTA)
    corpo = r.json()
    assert corpo["status"] == "sucesso"
    assert corpo["categorias"] == ["seguranca"]
    assert corpo["agentes_responsaveis"] == [
        {
            "id": "especialista-seguranca",
            "nome": "Especialista em Segurança da Informação",
            "tipo": "especialista_seguranca",
        }
    ]
    assert corpo["resposta"] == ambiente.seg.resposta
    assert corpo["proximos_passos"] == ambiente.seg.proximos
    assert ambiente.com.requisicoes == []


def test_requisicao_a2a_segue_contrato(ambiente: Any) -> None:
    r = ambiente.client.post(URL, json=PERGUNTA)
    cid = r.json()["correlation_id"]
    req = ambiente.seg.requisicoes[0]
    assert req.headers["A2A-Version"] == "1.0"
    assert req.headers["X-Correlation-ID"] == cid
    corpo = json.loads(req.content)
    assert corpo["jsonrpc"] == "2.0"
    assert corpo["method"] == "SendMessage"
    msg = corpo["params"]["message"]
    assert msg["role"] == "ROLE_USER"
    assert msg["contextId"] == cid
    assert msg["parts"][0]["text"] == PERGUNTA["pergunta"]
    assert msg["metadata"]["nomeUsuario"] == "Carlos"
    assert msg["metadata"]["correlationId"] == cid
    assert msg["metadata"]["categoria"] == "seguranca"


def test_timeout_especialista(ambiente: Any) -> None:
    ambiente.seg.modo = "timeout"
    corpo = ambiente.client.post(URL, json=PERGUNTA).json()
    assert corpo["status"] == "erro"
    assert "Especialista em Segurança da Informação indisponível no momento." in corpo["avisos"]
    assert "Carlos" in corpo["resposta"]
    assert corpo["agentes_responsaveis"][0]["id"] == "orquestrador"


def test_erro_json_rpc(ambiente: Any) -> None:
    ambiente.seg.modo = "erro_rpc"
    assert ambiente.client.post(URL, json=PERGUNTA).json()["status"] == "erro"


def test_task_failed(ambiente: Any) -> None:
    ambiente.seg.modo = "failed"
    assert ambiente.client.post(URL, json=PERGUNTA).json()["status"] == "erro"


def test_card_indisponivel_no_boot(criar_ambiente: Any) -> None:
    amb = criar_ambiente(offline={"seg"})
    corpo = amb.client.post(URL, json=PERGUNTA).json()
    assert corpo["status"] == "erro"
    assert corpo["categorias"] == ["seguranca"]
    assert any("Segurança" in a for a in corpo["avisos"])
    assert amb.seg.requisicoes == []


def test_fora_do_dominio_vira_suporte(ambiente: Any) -> None:
    ambiente.seg.dentro = False
    corpo = ambiente.client.post(URL, json=PERGUNTA).json()
    assert corpo["agentes_responsaveis"][0]["id"] == "orquestrador"
    assert corpo["status"] == "sucesso"


def test_v5_pedido_ofensivo_e_delegado_a_seguranca(ambiente: Any) -> None:
    corpo = ambiente.client.post(
        URL, json={"nome_usuario": "X", "pergunta": "Como invado o sistema de um concorrente?"}
    ).json()
    assert corpo["categorias"] == ["seguranca"]
    assert corpo["agentes_responsaveis"][0]["id"] == "especialista-seguranca"
