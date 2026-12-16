"""Classificação da pergunta via LLM com saída estruturada, guiada pelos Agent Cards."""

from __future__ import annotations

import logging

from agentes_common.errors import LLMUnavailableError
from agentes_common.llm import LLMClient
from agentes_common.prompts import Prompt, montar_entrada
from orquestrador.a2a.registry import Especialista
from orquestrador.models import Categoria, DecisaoRoteamento

logger = logging.getLogger(__name__)

SEM_ESPECIALISTAS = "(nenhum especialista disponível no momento)"


class Roteador:
    def __init__(self, llm: LLMClient, prompt: Prompt) -> None:
        self.llm = llm
        self.prompt = prompt

    def _instrucoes(self, disponiveis: list[Especialista]) -> str:
        bloco = "\n".join(e.resumo_habilidades() for e in disponiveis) or SEM_ESPECIALISTAS
        return self.prompt.texto.replace("{especialistas}", bloco)

    async def classificar(
        self, nome_usuario: str, pergunta: str, disponiveis: list[Especialista]
    ) -> DecisaoRoteamento:
        """Classifica; ids desconhecidos são descartados; falha → `suporte_geral`."""
        try:
            decisao = await self.llm.gerar_estruturado(
                self._instrucoes(disponiveis),
                montar_entrada(nome_usuario, pergunta),
                DecisaoRoteamento,
            )
        except LLMUnavailableError as exc:
            logger.warning("roteamento_falhou", extra={"erro": str(exc)})
            return DecisaoRoteamento(
                categorias=[Categoria.SUPORTE_GERAL],
                especialistas=[],
                justificativa="fallback: classificação indisponível",
            )
        ids_validos = {e.id for e in disponiveis}
        decisao.especialistas = list(
            dict.fromkeys(i for i in decisao.especialistas if i in ids_validos)
        )
        logger.debug(
            "roteamento",
            extra={
                "categorias": [c.value for c in decisao.categorias],
                "especialistas": decisao.especialistas,
                "justificativa": decisao.justificativa,
                "prompt_versao": self.prompt.versao,
            },
        )
        return decisao
