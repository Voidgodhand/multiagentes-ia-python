"""Blocos reutilizáveis pelos agentes especialistas (cada um continua sendo um serviço próprio).

Cada especialista fornece seu prompt, seu Agent Card e sua configuração; a mecânica de
responder via LLM, executar Tasks A2A e montar as rotas é compartilhada aqui.
"""

from __future__ import annotations

import logging

from a2a.helpers.proto_helpers import new_task_from_user_message, new_text_message
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.routes import (
    add_a2a_routes_to_fastapi,
    create_agent_card_routes,
    create_jsonrpc_routes,
)
from a2a.server.tasks import InMemoryTaskStore, TaskUpdater
from a2a.types import AgentCard, Role
from fastapi import FastAPI
from google.protobuf.json_format import MessageToDict
from pydantic import BaseModel, ConfigDict, Field, field_validator

from agentes_common.a2a_utils import construir_partes_resposta
from agentes_common.errors import LLMUnavailableError
from agentes_common.llm import LLMClient
from agentes_common.logging import correlation_id_var
from agentes_common.prompts import Prompt, montar_entrada

logger = logging.getLogger(__name__)

ROTA_A2A = "/a2a"
MAX_NOME = 100
MAX_PERGUNTA = 2000


def _sem_controle(valor: str, permitir_quebra: bool) -> str:
    valor = valor.strip()
    for ch in valor:
        if ord(ch) < 32 and not (permitir_quebra and ch in "\n\r\t"):
            raise ValueError("contém caracteres de controle")
    return valor


class PerguntaEspecialista(BaseModel):
    """Entrada do endpoint REST de teste direto do especialista."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [{"nome_usuario": "Carlos", "pergunta": "Os dados são criptografados?"}]
        },
    )

    nome_usuario: str = Field(min_length=1, max_length=MAX_NOME)
    pergunta: str = Field(min_length=1, max_length=MAX_PERGUNTA)

    @field_validator("nome_usuario", mode="before")
    @classmethod
    def _v_nome(cls, v: object) -> object:
        return _sem_controle(v, permitir_quebra=False) if isinstance(v, str) else v

    @field_validator("pergunta", mode="before")
    @classmethod
    def _v_pergunta(cls, v: object) -> object:
        return _sem_controle(v, permitir_quebra=True) if isinstance(v, str) else v


class SaidaLLMEspecialista(BaseModel):
    """Schema de saída estruturada pedido ao LLM pelo especialista."""

    resposta: str
    proximos_passos: list[str]
    dentro_do_dominio: bool


class RespostaEspecialista(SaidaLLMEspecialista):
    """Resposta do especialista (REST e artifact A2A)."""

    agente: str


class ServicoEspecialistaBase:
    """Responde perguntas do domínio do especialista usando o LLM e o prompt de sistema."""

    def __init__(self, agente_id: str, prompt: Prompt, llm: LLMClient) -> None:
        self.agente_id = agente_id
        self.prompt = prompt
        self.llm = llm

    async def responder(self, nome_usuario: str, pergunta: str) -> RespostaEspecialista:
        entrada = montar_entrada(nome_usuario, pergunta)
        saida = await self.llm.gerar_estruturado(self.prompt.texto, entrada, SaidaLLMEspecialista)
        logger.info(
            "pergunta_respondida",
            extra={
                "prompt_versao": self.prompt.versao,
                "dentro_do_dominio": saida.dentro_do_dominio,
            },
        )
        return RespostaEspecialista(agente=self.agente_id, **saida.model_dump())


class ExecutorEspecialista(AgentExecutor):
    """AgentExecutor A2A: submitted → working → completed (artifact) | failed | rejected."""

    def __init__(self, servico: ServicoEspecialistaBase) -> None:
        self.servico = servico

    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        assert context.message is not None  # noqa: S101 - garantido pelo SDK em SendMessage
        metadados = MessageToDict(context.message.metadata) if context.message.metadata else {}
        cid = str(metadados.get("correlationId") or context.context_id or "")
        token = correlation_id_var.set(cid or None)
        try:
            if context.current_task is None:
                await event_queue.enqueue_event(new_task_from_user_message(context.message))
            updater = TaskUpdater(event_queue, context.task_id or "", context.context_id or "")
            pergunta = context.get_user_input().strip()
            nome = str(metadados.get("nomeUsuario") or "cliente").strip()[:MAX_NOME] or "cliente"
            if not pergunta or len(pergunta) > MAX_PERGUNTA:
                await updater.reject(
                    new_text_message(
                        "Pergunta vazia ou maior que 2000 caracteres.", role=Role.ROLE_AGENT
                    )
                )
                return
            await updater.start_work()
            try:
                resposta = await self.servico.responder(nome, pergunta)
            except LLMUnavailableError as exc:
                logger.error("falha_llm_na_task", extra={"erro": str(exc)})
                await updater.failed(
                    new_text_message("Serviço de IA indisponível no momento.", role=Role.ROLE_AGENT)
                )
                return
            await updater.add_artifact(
                construir_partes_resposta(
                    resposta.agente,
                    resposta.resposta,
                    resposta.proximos_passos,
                    resposta.dentro_do_dominio,
                ),
                name="resposta-especialista",
            )
            await updater.complete()
        finally:
            correlation_id_var.reset(token)

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        updater = TaskUpdater(event_queue, context.task_id or "", context.context_id or "")
        await updater.cancel()


def montar_rotas_a2a(app: FastAPI, card: AgentCard, executor: AgentExecutor) -> None:
    """Agent Card em /.well-known/agent-card.json e JSON-RPC (SendMessage) em /a2a."""
    handler = DefaultRequestHandler(
        agent_executor=executor, task_store=InMemoryTaskStore(), agent_card=card
    )
    add_a2a_routes_to_fastapi(
        app,
        agent_card_routes=create_agent_card_routes(card),
        jsonrpc_routes=create_jsonrpc_routes(handler, rpc_url=ROTA_A2A),
    )
