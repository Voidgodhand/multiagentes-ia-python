"""Consolidação de respostas de múltiplos especialistas em uma resposta única."""

from __future__ import annotations

import logging

from agentes_common.errors import LLMUnavailableError
from agentes_common.llm import LLMClient
from agentes_common.prompts import Prompt, montar_entrada
from orquestrador.a2a.cliente import ResultadoEspecialista
from orquestrador.models import SaidaLLMResposta

logger = logging.getLogger(__name__)


class Consolidador:
    def __init__(self, llm: LLMClient, prompt: Prompt) -> None:
        self.llm = llm
        self.prompt = prompt

    async def consolidar(
        self,
        nome_usuario: str,
        pergunta: str,
        contribuicoes: list[ResultadoEspecialista],
        avisos: list[str],
    ) -> tuple[str, list[str]]:
        blocos = [
            f"### Contribuição de {c.especialista.nome}\n{c.resposta}\n"
            f"Próximos passos: {'; '.join(c.proximos_passos) or '-'}"
            for c in contribuicoes
        ]
        extras = {"Contribuições dos especialistas": "\n\n" + "\n\n".join(blocos)}
        if avisos:
            extras["Avisos"] = " | ".join(avisos)
        try:
            saida = await self.llm.gerar_estruturado(
                self.prompt.texto, montar_entrada(nome_usuario, pergunta, extras), SaidaLLMResposta
            )
            return saida.resposta, saida.proximos_passos
        except LLMUnavailableError as exc:
            # Fallback determinístico: concatena as contribuições.
            logger.warning("consolidacao_falhou", extra={"erro": str(exc)})
            texto = "\n\n".join(f"{c.especialista.nome}: {c.resposta}" for c in contribuicoes)
            passos = list(dict.fromkeys(p for c in contribuicoes for p in c.proximos_passos))
            return texto, passos
