"""Configuração do especialista comercial."""

from __future__ import annotations

from pathlib import Path

from agentes_common.config import Settings

AGENTE_ID = "especialista-comercial"
DIR_PROMPTS_PADRAO = Path(__file__).resolve().parents[2] / "prompts"


class SettingsEspecialista(Settings):
    agent_public_url: str = "http://localhost:8002"
    prompts_dir: Path = DIR_PROMPTS_PADRAO
