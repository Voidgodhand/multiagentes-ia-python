"""Servidor A2A: Agent Card em /.well-known/agent-card.json e JSON-RPC em POST /a2a."""

from __future__ import annotations

from fastapi import FastAPI

from agentes_common.especialista_base import montar_rotas_a2a
from especialista_seguranca.a2a.card import criar_agent_card
from especialista_seguranca.a2a.executor import ExecutorEspecialista
from especialista_seguranca.config import SettingsEspecialista
from especialista_seguranca.services.especialista import ServicoEspecialista


def montar_servidor_a2a(
    app: FastAPI, settings: SettingsEspecialista, servico: ServicoEspecialista
) -> None:
    montar_rotas_a2a(
        app,
        criar_agent_card(settings.agent_public_url, settings.agent_version),
        ExecutorEspecialista(servico),
    )
