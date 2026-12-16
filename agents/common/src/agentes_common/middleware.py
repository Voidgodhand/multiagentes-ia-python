"""Middlewares ASGI: id de correlação e limite de tamanho do corpo."""

from __future__ import annotations

import json
import re
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from agentes_common.errors import CodigoErro, corpo_erro
from agentes_common.logging import correlation_id_var

CORRELATION_HEADER = "X-Correlation-ID"
_ID_VALIDO = re.compile(r"^[A-Za-z0-9\-]{8,64}$")


class CorrelationIdMiddleware:
    """Lê/gera `X-Correlation-ID`, grava no contextvar e devolve no cabeçalho da resposta."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        recebido = None
        for nome, valor in scope.get("headers", []):
            if nome.lower() == CORRELATION_HEADER.lower().encode():
                recebido = valor.decode("latin-1").strip()
                break
        cid = recebido if recebido and _ID_VALIDO.match(recebido) else str(uuid.uuid4())
        token = correlation_id_var.set(cid)

        async def enviar(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((CORRELATION_HEADER.encode(), cid.encode()))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, enviar)
        finally:
            correlation_id_var.reset(token)


class _CorpoGrandeError(Exception):
    pass


class LimiteCorpoMiddleware:
    """Rejeita requisições com corpo maior que `max_bytes` (padrão 16 KB) com HTTP 413."""

    def __init__(self, app: ASGIApp, max_bytes: int = 16 * 1024) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def _responder_413(self, send: Send) -> None:
        corpo = json.dumps(
            corpo_erro(
                CodigoErro.PAYLOAD_TOO_LARGE,
                f"O corpo da requisição excede o limite de {self.max_bytes // 1024} KB.",
            ),
            ensure_ascii=False,
        ).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(corpo)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": corpo})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        for nome, valor in scope.get("headers", []):
            if nome.lower() == b"content-length" and valor.isdigit():
                if int(valor) > self.max_bytes:
                    await self._responder_413(send)
                    return
        total = 0
        iniciado = False

        async def receber() -> Message:
            nonlocal total
            message = await receive()
            if message["type"] == "http.request":
                total += len(message.get("body", b""))
                if total > self.max_bytes:
                    raise _CorpoGrandeError
            return message

        async def enviar(message: Message) -> None:
            nonlocal iniciado
            if message["type"] == "http.response.start":
                iniciado = True
            await send(message)

        try:
            await self.app(scope, receber, enviar)
        except _CorpoGrandeError:
            if not iniciado:
                await self._responder_413(send)
