"""Aplicação FastAPI do orquestrador.

Execução: `uvicorn --factory orquestrador.main:criar_app --port 8000`
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from a2a.utils.constants import PROTOCOL_VERSION_1_0, VERSION_HEADER
from fastapi import FastAPI

from agentes_common.app_base import configurar_app
from agentes_common.especialista_base import montar_rotas_a2a
from agentes_common.llm import LLMClient, criar_llm_client
from agentes_common.logging import configure_logging, obter_correlation_id
from agentes_common.middleware import CORRELATION_HEADER
from agentes_common.prompts import carregar_prompt, carregar_prompt_com_base
from orquestrador.a2a.card import ExecutorOrquestrador, criar_agent_card
from orquestrador.a2a.cliente import ClienteA2A
from orquestrador.a2a.registry import RegistroAgentes
from orquestrador.api.routes import router
from orquestrador.config import SettingsOrquestrador
from orquestrador.services.atendimento import ServicoAtendimento
from orquestrador.services.consolidador import Consolidador
from orquestrador.services.roteador import Roteador

logger = logging.getLogger(__name__)

DESCRICAO = """
Ponto de entrada único do atendimento da **TechNova Soluções em TI**.

- `POST /api/v1/atendimentos`: recebe nome + pergunta e retorna resposta estruturada.
- Perguntas de **segurança** e **comerciais** são delegadas aos especialistas via **A2A v1.0**
  (descobertos pelos Agent Cards).
- `GET /.well-known/agent-card.json`: Agent Card do orquestrador.
"""


async def _cabecalhos_saida(request: httpx.Request) -> None:
    """Propaga correlação e versão do A2A em toda requisição aos especialistas."""
    cid = obter_correlation_id()
    if cid:
        request.headers[CORRELATION_HEADER] = cid
    request.headers.setdefault(VERSION_HEADER, PROTOCOL_VERSION_1_0)


def criar_app(
    settings: SettingsOrquestrador | None = None,
    llm: LLMClient | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> FastAPI:
    settings = settings or SettingsOrquestrador()
    configure_logging("orquestrador", settings.log_level)
    llm = llm or criar_llm_client(settings)
    http = http_client or httpx.AsyncClient(event_hooks={"request": [_cabecalhos_saida]})
    if http_client is not None:
        http.event_hooks["request"].append(_cabecalhos_saida)

    registro = RegistroAgentes(
        settings.lista_especialistas(),
        http,
        ttl_segundos=settings.agent_card_ttl_seconds,
        retentativa_segundos=settings.agent_card_retry_seconds,
        timeout_card_segundos=settings.agent_card_timeout_seconds,
    )
    prompts = settings.prompts_dir
    servico = ServicoAtendimento(
        llm=llm,
        prompt_suporte=carregar_prompt_com_base(
            prompts / "suporte.md", settings.knowledge_dir / "base_conhecimento.md"
        ),
        roteador=Roteador(llm, carregar_prompt(prompts / "roteador.md")),
        consolidador=Consolidador(llm, carregar_prompt(prompts / "consolidador.md")),
        registro=registro,
        cliente_a2a=ClienteA2A(http, settings.specialist_timeout_seconds),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # Falha ao carregar cards não impede o boot (US4).
        await registro.carregar_todos()
        logger.info("orquestrador_iniciado", extra={"especialistas": registro.estado()})
        yield
        if http_client is None:
            await http.aclose()

    app = FastAPI(
        title="Agente Orquestrador - Atendimento TechNova",
        version=settings.agent_version,
        description=DESCRICAO,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.servico = servico
    app.state.registro = registro
    configurar_app(app, settings)
    app.include_router(router)
    montar_rotas_a2a(
        app,
        criar_agent_card(settings.agent_public_url, settings.agent_version),
        ExecutorOrquestrador(servico),
    )
    return app
