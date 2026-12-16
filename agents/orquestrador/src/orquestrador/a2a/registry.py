"""Registro de especialistas descobertos via Agent Card (A2A), com cache/TTL e recarga."""

from __future__ import annotations

import asyncio
import logging
import re
import time
import unicodedata
from dataclasses import dataclass, field

import httpx
from a2a.client import A2ACardResolver
from a2a.types import AgentCard

from orquestrador.models import NOME_PADRAO_POR_TIPO, TipoAgente

logger = logging.getLogger(__name__)


def _slug(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")


def tipo_por_id(ident: str) -> TipoAgente | None:
    if "seguranca" in ident:
        return TipoAgente.ESPECIALISTA_SEGURANCA
    if "comercial" in ident:
        return TipoAgente.ESPECIALISTA_COMERCIAL
    return None


@dataclass
class Especialista:
    url_base: str
    id_configurado: str | None = None
    card: AgentCard | None = None
    disponivel: bool = False
    carregado_em: float = 0.0
    tentado_em: float = 0.0
    erro: str | None = field(default=None, repr=False)

    @property
    def id(self) -> str:
        if self.id_configurado:
            return self.id_configurado
        if self.card is not None:
            return _slug(self.card.name)
        return _slug(self.url_base.split("//")[-1])

    @property
    def tipo(self) -> TipoAgente | None:
        return tipo_por_id(self.id) or (tipo_por_id(_slug(self.card.name)) if self.card else None)

    @property
    def nome(self) -> str:
        if self.card is not None and self.card.name:
            return self.card.name
        tipo = self.tipo
        return NOME_PADRAO_POR_TIPO[tipo] if tipo else self.id

    @property
    def url_a2a(self) -> str | None:
        if self.card is None or not self.card.supported_interfaces:
            return None
        return str(self.card.supported_interfaces[0].url)

    def resumo_habilidades(self) -> str:
        """Texto com as habilidades do Agent Card, injetado no prompt do roteador."""
        assert self.card is not None  # noqa: S101
        linhas = [f"- id: `{self.id}` — {self.card.name}: {self.card.description}"]
        for skill in self.card.skills:
            linhas.append(
                f"  - habilidade `{skill.id}` ({skill.name}): {skill.description} "
                f"| tags: {', '.join(skill.tags)} | exemplos: {' / '.join(skill.examples)}"
            )
        return "\n".join(linhas)


class RegistroAgentes:
    """Descobre especialistas por URLs configuradas, lendo `/.well-known/agent-card.json`."""

    def __init__(
        self,
        entradas: list[tuple[str | None, str]],
        http: httpx.AsyncClient,
        ttl_segundos: float = 300.0,
        retentativa_segundos: float = 10.0,
        timeout_card_segundos: float = 3.0,
    ) -> None:
        self._especialistas = [Especialista(url_base=u, id_configurado=i) for i, u in entradas]
        self._http = http
        self._ttl = ttl_segundos
        self._retentativa = retentativa_segundos
        self._timeout = timeout_card_segundos
        self._lock = asyncio.Lock()

    @property
    def todos(self) -> list[Especialista]:
        return list(self._especialistas)

    async def _carregar(self, esp: Especialista) -> None:
        esp.tentado_em = time.monotonic()
        try:
            resolver = A2ACardResolver(self._http, esp.url_base)
            card = await resolver.get_agent_card(http_kwargs={"timeout": self._timeout})
            if not card.supported_interfaces or not card.skills:
                raise ValueError("Agent Card sem interface ou sem skills")
        except Exception as exc:
            esp.disponivel = False
            esp.erro = type(exc).__name__
            logger.warning(
                "agent_card_indisponivel", extra={"especialista": esp.id, "erro": esp.erro}
            )
            return
        esp.card = card
        esp.disponivel = True
        esp.erro = None
        esp.carregado_em = time.monotonic()
        logger.info(
            "agent_card_carregado",
            extra={"especialista": esp.id, "skills": [s.id for s in card.skills]},
        )

    def _precisa_recarregar(self, esp: Especialista, agora: float) -> bool:
        if esp.disponivel:
            return agora - esp.carregado_em >= self._ttl
        return agora - esp.tentado_em >= self._retentativa

    async def carregar_todos(self) -> None:
        async with self._lock:
            await asyncio.gather(*(self._carregar(e) for e in self._especialistas))

    async def disponiveis(self) -> list[Especialista]:
        """Especialistas disponíveis, recarregando cards expirados ou que falharam antes."""
        agora = time.monotonic()
        pendentes = [e for e in self._especialistas if self._precisa_recarregar(e, agora)]
        if pendentes:
            async with self._lock:
                await asyncio.gather(*(self._carregar(e) for e in pendentes))
        return [e for e in self._especialistas if e.disponivel]

    def obter(self, ident: str) -> Especialista | None:
        return next((e for e in self._especialistas if e.id == ident), None)

    def por_tipo(self, tipo: TipoAgente) -> Especialista | None:
        return next((e for e in self._especialistas if e.tipo == tipo), None)

    def marcar_falha(self, esp: Especialista) -> None:
        """Após falha de envio, força nova leitura do card na próxima requisição."""
        esp.disponivel = False
        esp.tentado_em = 0.0

    def estado(self) -> dict[str, str]:
        return {e.id: "ok" if e.disponivel else "indisponivel" for e in self._especialistas}
