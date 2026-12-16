"""Rotas REST do orquestrador."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Request

from agentes_common.errors import RESPOSTAS_ERRO_OPENAPI
from agentes_common.health import HealthStatus
from orquestrador.a2a.registry import RegistroAgentes
from orquestrador.models import RespostaAtendimento, SolicitacaoAtendimento
from orquestrador.services.atendimento import ServicoAtendimento

router = APIRouter()

EXEMPLOS = {
    "suporte": {
        "summary": "Dúvida de suporte",
        "value": {"nome_usuario": "Maria", "pergunta": "Como abro um chamado de suporte?"},
    },
    "seguranca": {
        "summary": "Pergunta de segurança",
        "value": {
            "nome_usuario": "Carlos",
            "pergunta": "Como vocês protegem as senhas dos usuários?",
        },
    },
    "comercial": {
        "summary": "Pergunta comercial",
        "value": {
            "nome_usuario": "João",
            "pergunta": "Quanto custa licenciar o software de gestão?",
        },
    },
    "multidominio": {
        "summary": "Segurança + comercial",
        "value": {
            "nome_usuario": "Ana",
            "pergunta": "Quanto custa o plano com 2FA e como ele protege meus dados?",
        },
    },
}


def obter_servico(request: Request) -> ServicoAtendimento:
    servico: ServicoAtendimento = request.app.state.servico
    return servico


def obter_registro(request: Request) -> RegistroAgentes:
    registro: RegistroAgentes = request.app.state.registro
    return registro


@router.post(
    "/api/v1/atendimentos",
    tags=["Atendimento"],
    operation_id="criarAtendimento",
    summary="Realiza um atendimento (pergunta do usuário)",
    description=(
        "Recebe o nome do usuário e a pergunta. Dúvidas gerais e de suporte são respondidas "
        "pelo orquestrador; perguntas de segurança e comerciais são delegadas aos especialistas "
        "via protocolo A2A. Sempre retorna uma resposta estruturada (status `sucesso`, "
        "`parcial` ou `erro`)."
    ),
    response_model=RespostaAtendimento,
    responses=RESPOSTAS_ERRO_OPENAPI,
)
async def criar_atendimento(
    solicitacao: Annotated[SolicitacaoAtendimento, Body(openapi_examples=EXEMPLOS)],
    servico: Annotated[ServicoAtendimento, Depends(obter_servico)],
) -> RespostaAtendimento:
    return await servico.atender(solicitacao)


@router.get(
    "/health",
    tags=["Operacional"],
    operation_id="health",
    summary="Verificação de saúde",
    response_model=HealthStatus,
)
async def health(
    request: Request, registro: Annotated[RegistroAgentes, Depends(obter_registro)]
) -> HealthStatus:
    dependencias = registro.estado()
    status = "ok" if all(v == "ok" for v in dependencias.values()) else "degradado"
    return HealthStatus(
        status=status,
        agente="orquestrador",
        versao=request.app.version,
        dependencias=dependencias,
    )
