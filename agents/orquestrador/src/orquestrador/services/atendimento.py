"""Fluxo do atendimento: classificar → responder ou delegar (A2A) → consolidar → resposta."""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from datetime import UTC, datetime

from agentes_common.errors import LLMUnavailableError
from agentes_common.llm import LLMClient
from agentes_common.logging import obter_correlation_id
from agentes_common.prompts import Prompt, montar_entrada
from orquestrador.a2a.cliente import ClienteA2A, ResultadoEspecialista
from orquestrador.a2a.registry import Especialista, RegistroAgentes
from orquestrador.models import (
    AGENTE_ORQUESTRADOR,
    NOME_PADRAO_POR_TIPO,
    TIPO_POR_CATEGORIA,
    AgenteResponsavel,
    Categoria,
    RespostaAtendimento,
    SaidaLLMResposta,
    SolicitacaoAtendimento,
    StatusAtendimento,
    TipoAgente,
)
from orquestrador.services.consolidador import Consolidador
from orquestrador.services.roteador import Roteador

logger = logging.getLogger(__name__)


def _aviso_indisponivel(nome: str) -> str:
    return f"{nome} indisponível no momento."


class ServicoAtendimento:
    def __init__(
        self,
        llm: LLMClient,
        prompt_suporte: Prompt,
        roteador: Roteador,
        consolidador: Consolidador,
        registro: RegistroAgentes,
        cliente_a2a: ClienteA2A,
    ) -> None:
        self.llm = llm
        self.prompt_suporte = prompt_suporte
        self.roteador = roteador
        self.consolidador = consolidador
        self.registro = registro
        self.cliente_a2a = cliente_a2a

    # ------------------------------------------------------------------ respostas diretas

    async def _responder_suporte(
        self, sol: SolicitacaoAtendimento
    ) -> tuple[str, list[str], StatusAtendimento, list[str]]:
        try:
            saida = await self.llm.gerar_estruturado(
                self.prompt_suporte.texto,
                montar_entrada(sol.nome_usuario, sol.pergunta),
                SaidaLLMResposta,
            )
            return saida.resposta, saida.proximos_passos, StatusAtendimento.SUCESSO, []
        except LLMUnavailableError:
            return (
                f"Olá, {sol.nome_usuario}! No momento não consegui processar sua pergunta. "
                "Por favor, tente novamente em alguns minutos.",
                ["Tente novamente mais tarde."],
                StatusAtendimento.ERRO,
                ["Serviço de IA indisponível no momento."],
            )

    # ------------------------------------------------------------------ seleção de alvos

    def _selecionar_alvos(
        self, categorias: list[Categoria], escolhidos: list[str], disponiveis: list[Especialista]
    ) -> tuple[list[tuple[Especialista, Categoria]], list[str]]:
        """Combina a escolha do LLM com as categorias; detecta domínios sem especialista."""
        por_id = {e.id: e for e in disponiveis}
        alvos: dict[str, tuple[Especialista, Categoria]] = {}
        for ident in escolhidos:
            esp = por_id[ident]
            cat = next(
                (c for c, t in TIPO_POR_CATEGORIA.items() if t == esp.tipo), Categoria.SUPORTE_GERAL
            )
            alvos[ident] = (esp, cat)
        indisponiveis: list[str] = []
        for cat in categorias:
            tipo = TIPO_POR_CATEGORIA.get(cat)
            if tipo is None or any(e.tipo == tipo for e, _ in alvos.values()):
                continue
            candidato = next((e for e in disponiveis if e.tipo == tipo), None)
            if candidato is not None:
                alvos[candidato.id] = (candidato, cat)
            else:
                configurado = self.registro.por_tipo(tipo)
                nome = configurado.nome if configurado else NOME_PADRAO_POR_TIPO[tipo]
                indisponiveis.append(nome)
        return list(alvos.values()), indisponiveis

    # ------------------------------------------------------------------ fluxo principal

    async def atender(self, sol: SolicitacaoAtendimento) -> RespostaAtendimento:
        inicio = time.perf_counter()
        disponiveis = await self.registro.disponiveis()
        decisao = await self.roteador.classificar(sol.nome_usuario, sol.pergunta, disponiveis)
        categorias = decisao.categorias
        alvos, indisponiveis = self._selecionar_alvos(
            categorias, decisao.especialistas, disponiveis
        )
        avisos = [_aviso_indisponivel(n) for n in indisponiveis]
        agentes: list[AgenteResponsavel] = [AGENTE_ORQUESTRADOR]
        proximos: list[str] = []

        if not alvos and not indisponiveis:
            resposta, proximos, status, extra = await self._responder_suporte(sol)
            avisos += extra
        elif not alvos:
            nomes = " e ".join(indisponiveis)
            resposta = (
                f"Olá, {sol.nome_usuario}! No momento nosso {nomes} está indisponível. "
                "Por favor, tente novamente em alguns minutos."
            )
            proximos = ["Tente novamente mais tarde."]
            status = StatusAtendimento.ERRO
        else:
            resposta, proximos, status, agentes, avisos = await self._delegar(sol, alvos, avisos)

        resultado = RespostaAtendimento(
            id_atendimento=uuid.uuid4(),
            nome_usuario=sol.nome_usuario,
            pergunta=sol.pergunta,
            categorias=categorias,
            agentes_responsaveis=agentes,
            resposta=resposta,
            proximos_passos=proximos,
            status=status,
            avisos=avisos,
            correlation_id=obter_correlation_id() or str(uuid.uuid4()),
            criado_em=datetime.now(UTC),
            duracao_ms=int((time.perf_counter() - inicio) * 1000),
        )
        logger.info(
            "atendimento_concluido",
            extra={
                "categorias": [c.value for c in categorias],
                "agentes": [a.id for a in agentes],
                "status": status.value,
                "duracao_ms": resultado.duracao_ms,
            },
        )
        return resultado

    async def _delegar(
        self,
        sol: SolicitacaoAtendimento,
        alvos: list[tuple[Especialista, Categoria]],
        avisos: list[str],
    ) -> tuple[str, list[str], StatusAtendimento, list[AgenteResponsavel], list[str]]:
        resultados: list[ResultadoEspecialista] = await asyncio.gather(
            *(
                self.cliente_a2a.enviar(esp, sol.pergunta, sol.nome_usuario, cat.value)
                for esp, cat in alvos
            )
        )
        falhas = [r for r in resultados if not r.sucesso]
        for r in falhas:
            self.registro.marcar_falha(r.especialista)
            avisos.append(_aviso_indisponivel(r.especialista.nome))
        contribs = [r for r in resultados if r.sucesso and r.dentro_do_dominio]

        if not contribs:
            if falhas:
                nomes = " e ".join(r.especialista.nome for r in falhas)
                return (
                    f"Olá, {sol.nome_usuario}! No momento nosso {nomes} está indisponível. "
                    "Por favor, tente novamente em alguns minutos.",
                    ["Tente novamente mais tarde."],
                    StatusAtendimento.ERRO,
                    [AGENTE_ORQUESTRADOR],
                    avisos,
                )
            # Especialistas indicaram que a pergunta não é do domínio deles → suporte geral.
            resposta, proximos, status, extra = await self._responder_suporte(sol)
            return resposta, proximos, status, [AGENTE_ORQUESTRADOR], avisos + extra

        agentes = [
            AgenteResponsavel(
                id=r.especialista.id,
                nome=r.especialista.nome,
                tipo=r.especialista.tipo or TipoAgente.ORQUESTRADOR,
            )
            for r in contribs
        ]
        parcial = bool(falhas) or bool(avisos)
        status = StatusAtendimento.PARCIAL if parcial else StatusAtendimento.SUCESSO
        if len(contribs) == 1:
            return contribs[0].resposta, contribs[0].proximos_passos, status, agentes, avisos
        resposta, proximos = await self.consolidador.consolidar(
            sol.nome_usuario, sol.pergunta, contribs, avisos
        )
        return resposta, proximos, status, agentes, avisos
