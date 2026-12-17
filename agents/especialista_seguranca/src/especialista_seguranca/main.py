"""Aplicação FastAPI do especialista de segurança.

Execução: `uvicorn --factory especialista_seguranca.main:criar_app --port 8001`
"""

from __future__ import annotations

from fastapi import FastAPI

from agentes_common.app_base import configurar_app
from agentes_common.llm import LLMClient, criar_llm_client
from agentes_common.logging import configure_logging
from agentes_common.prompts import carregar_prompt_com_base
from especialista_seguranca.a2a.servidor import montar_servidor_a2a
from especialista_seguranca.api.routes import router
from especialista_seguranca.config import AGENTE_ID, SettingsEspecialista
from especialista_seguranca.services.especialista import ServicoEspecialista

DESCRICAO = """
Especialista em **Segurança da Informação** da TechNova Soluções em TI.

- `GET /.well-known/agent-card.json`: Agent Card (A2A v1.0) com as habilidades.
- `POST /a2a`: endpoint JSON-RPC 2.0 do protocolo A2A (`SendMessage`), usado pelo orquestrador.
- `POST /api/v1/perguntas`: teste direto do especialista.
"""


def criar_app(
    settings: SettingsEspecialista | None = None, llm: LLMClient | None = None
) -> FastAPI:
    settings = settings or SettingsEspecialista()
    configure_logging(AGENTE_ID, settings.log_level)
    servico = ServicoEspecialista(
        carregar_prompt_com_base(
            settings.prompts_dir / "sistema.md",
            settings.knowledge_dir / "base_conhecimento.md",
        ),
        llm or criar_llm_client(settings),
    )
    app = FastAPI(
        title="Especialista em Segurança da Informação - TechNova",
        version=settings.agent_version,
        description=DESCRICAO,
    )
    app.state.settings = settings
    app.state.servico = servico
    configurar_app(app, settings)
    app.include_router(router)
    montar_servidor_a2a(app, settings, servico)
    return app
