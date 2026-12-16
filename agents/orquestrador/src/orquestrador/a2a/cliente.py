"""Cliente A2A do orquestrador: envia `SendMessage` (bloqueante) aos especialistas."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field

import httpx
from a2a.client import ClientCallContext, ClientConfig, ClientFactory
from a2a.types import SendMessageConfiguration, SendMessageRequest

from agentes_common.a2a_utils import construir_mensagem_usuario, extrair_resultado
from agentes_common.logging import obter_correlation_id
from orquestrador.a2a.registry import Especialista

logger = logging.getLogger(__name__)


@dataclass
class ResultadoEspecialista:
    especialista: Especialista
    sucesso: bool
    resposta: str = ""
    proximos_passos: list[str] = field(default_factory=list)
    dentro_do_dominio: bool = True
    erro: str | None = None


class ClienteA2A:
    """Encapsula a chamada A2A; nunca lança exceção ao serviço (retorna falha estruturada)."""

    def __init__(self, http: httpx.AsyncClient, timeout_segundos: float = 20.0) -> None:
        self._http = http
        self._timeout = timeout_segundos
        self._fabrica = ClientFactory(ClientConfig(streaming=False, httpx_client=http))

    async def enviar(
        self, esp: Especialista, pergunta: str, nome_usuario: str, categoria: str
    ) -> ResultadoEspecialista:
        if esp.card is None:
            return ResultadoEspecialista(esp, False, erro="sem Agent Card")
        cid = obter_correlation_id() or ""
        mensagem = construir_mensagem_usuario(pergunta, nome_usuario, categoria, cid)
        requisicao = SendMessageRequest(
            message=mensagem,
            configuration=SendMessageConfiguration(
                accepted_output_modes=["text/plain", "application/json"],
                return_immediately=False,
            ),
        )
        inicio = time.perf_counter()
        try:
            cliente = self._fabrica.create(esp.card)
            async with asyncio.timeout(self._timeout):
                resultado = None
                async for evento in cliente.send_message(
                    requisicao, context=ClientCallContext(timeout=self._timeout)
                ):
                    if evento.HasField("task"):
                        resultado = extrair_resultado(evento.task)
        except TimeoutError:
            return self._falha(esp, inicio, "timeout")
        except Exception as exc:
            return self._falha(esp, inicio, type(exc).__name__)
        if resultado is None:
            return self._falha(esp, inicio, "resposta sem Task")
        if not resultado.concluida:
            return self._falha(esp, inicio, resultado.estado)
        logger.info(
            "especialista_respondeu",
            extra={
                "especialista": esp.id,
                "latency_ms": int((time.perf_counter() - inicio) * 1000),
                "dentro_do_dominio": resultado.dentro_do_dominio,
            },
        )
        return ResultadoEspecialista(
            esp,
            True,
            resposta=resultado.resposta,
            proximos_passos=resultado.proximos_passos,
            dentro_do_dominio=resultado.dentro_do_dominio,
        )

    @staticmethod
    def _falha(esp: Especialista, inicio: float, motivo: str) -> ResultadoEspecialista:
        logger.warning(
            "especialista_falhou",
            extra={
                "especialista": esp.id,
                "motivo": motivo,
                "latency_ms": int((time.perf_counter() - inicio) * 1000),
            },
        )
        return ResultadoEspecialista(esp, False, erro=motivo)
