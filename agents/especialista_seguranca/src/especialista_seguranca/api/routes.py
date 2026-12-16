"""Rotas REST do especialista (teste direto via Swagger e saúde)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from agentes_common.errors import RESPOSTAS_ERRO_OPENAPI, ErrorResponse
from agentes_common.health import HealthStatus
from especialista_seguranca.config import AGENTE_ID
from especialista_seguranca.models import PerguntaEspecialista, RespostaEspecialista
from especialista_seguranca.services.especialista import ServicoEspecialista

router = APIRouter()


def obter_servico(request: Request) -> ServicoEspecialista:
    servico: ServicoEspecialista = request.app.state.servico
    return servico


@router.post(
    "/api/v1/perguntas",
    tags=["Teste direto"],
    operation_id="responderPergunta",
    summary="Responde diretamente uma pergunta do domínio (teste/demonstração)",
    description="Não é usado pelo orquestrador, que se comunica apenas via A2A (`POST /a2a`).",
    response_model=RespostaEspecialista,
    responses={
        **RESPOSTAS_ERRO_OPENAPI,
        503: {"model": ErrorResponse, "description": "Serviço de IA indisponível"},
    },
)
async def responder(
    pergunta: PerguntaEspecialista,
    servico: Annotated[ServicoEspecialista, Depends(obter_servico)],
) -> RespostaEspecialista:
    return await servico.responder(pergunta.nome_usuario, pergunta.pergunta)


@router.get("/health", tags=["Operacional"], operation_id="health", response_model=HealthStatus)
async def health(request: Request) -> HealthStatus:
    return HealthStatus(status="ok", agente=AGENTE_ID, versao=request.app.version)
