"""Serviço do especialista de segurança."""

from __future__ import annotations

from agentes_common.especialista_base import ServicoEspecialistaBase
from agentes_common.llm import LLMClient
from agentes_common.prompts import Prompt
from especialista_seguranca.config import AGENTE_ID


class ServicoEspecialista(ServicoEspecialistaBase):
    def __init__(self, prompt: Prompt, llm: LLMClient) -> None:
        super().__init__(AGENTE_ID, prompt, llm)
