"""Agent Card do orquestrador e executor A2A que expõe o atendimento pelo protocolo."""

from __future__ import annotations

from typing import TYPE_CHECKING

from a2a.helpers.proto_helpers import new_task_from_user_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import TaskUpdater
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentInterface,
    AgentProvider,
    AgentSkill,
)
from google.protobuf.json_format import MessageToDict
from pydantic import ValidationError

from agentes_common.a2a_utils import PROTOCOLO_A2A, construir_partes_resposta
from agentes_common.especialista_base import ROTA_A2A
from agentes_common.logging import correlation_id_var
from orquestrador.models import SolicitacaoAtendimento

if TYPE_CHECKING:
    from orquestrador.services.atendimento import ServicoAtendimento


def criar_agent_card(url_publica: str, versao: str) -> AgentCard:
    return AgentCard(
        name="Orquestrador de Atendimento",
        description=(
            "Ponto de entrada do atendimento da TechNova Soluções em TI: responde suporte "
            "técnico e dúvidas gerais e delega perguntas de segurança e comerciais aos "
            "especialistas via A2A."
        ),
        version=versao,
        provider=AgentProvider(
            organization="TechNova Soluções em TI", url="https://technova.example"
        ),
        supported_interfaces=[
            AgentInterface(
                url=url_publica.rstrip("/") + ROTA_A2A,
                protocol_binding="JSONRPC",
                protocol_version=PROTOCOLO_A2A,
            )
        ],
        capabilities=AgentCapabilities(streaming=False, push_notifications=False),
        default_input_modes=["text/plain"],
        default_output_modes=["text/plain", "application/json"],
        skills=[
            AgentSkill(
                id="atendimento-suporte",
                name="Suporte técnico e dúvidas gerais",
                description="Suporte técnico e dúvidas gerais sobre a TechNova; encaminha "
                "temas de segurança e comerciais aos especialistas.",
                tags=["suporte", "atendimento", "chamados", "duvidas"],
                examples=["Como abro um chamado de suporte?", "Qual o horário de atendimento?"],
            )
        ],
    )


class ExecutorOrquestrador(AgentExecutor):
    """Permite que outros agentes A2A usem o atendimento (resposta estruturada no artifact)."""

    def __init__(self, servico: ServicoAtendimento) -> None:
        self.servico = servico

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        assert context.message is not None  # noqa: S101
        meta = MessageToDict(context.message.metadata) if context.message.metadata else {}
        token = correlation_id_var.set(str(meta.get("correlationId") or context.context_id))
        try:
            if context.current_task is None:
                await event_queue.enqueue_event(new_task_from_user_message(context.message))
            updater = TaskUpdater(event_queue, context.task_id or "", context.context_id or "")
            try:
                sol = SolicitacaoAtendimento(
                    nome_usuario=str(meta.get("nomeUsuario") or "cliente"),
                    pergunta=context.get_user_input(),
                )
            except ValidationError:
                await updater.reject()
                return
            await updater.start_work()
            resp = await self.servico.atender(sol)
            await updater.add_artifact(
                construir_partes_resposta(
                    "orquestrador", resp.resposta, resp.proximos_passos, True
                ),
                name="resposta-atendimento",
            )
            await updater.complete()
        finally:
            correlation_id_var.reset(token)

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        await TaskUpdater(event_queue, context.task_id or "", context.context_id or "").cancel()
