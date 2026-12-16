"""Configuração do especialista de segurança."""

from __future__ import annotations

from pathlib import Path

from agentes_common.config import Settings

AGENTE_ID = "especialista-seguranca"
DIR_PROMPTS_PADRAO = Path(__file__).resolve().parents[2] / "prompts"


class SettingsEspecialista(Settings):
    agent_public_url: str = "http://localhost:8001"
    prompts_dir: Path = DIR_PROMPTS_PADRAO
