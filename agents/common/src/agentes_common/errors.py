"""Formato de erro padronizado (ErrorResponse) e handlers de exceção comuns aos 3 agentes."""

from __future__ import annotations

import logging
from enum import StrEnum

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from agentes_common.logging import obter_correlation_id

logger = logging.getLogger(__name__)


class CodigoErro(StrEnum):
    VALIDATION_ERROR = "VALIDATION_ERROR"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    LLM_UNAVAILABLE = "LLM_UNAVAILABLE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class ErrorDetail(BaseModel):
    campo: str
    problema: str


class ErrorBody(BaseModel):
    codigo: CodigoErro
    mensagem: str
    detalhes: list[ErrorDetail] = Field(default_factory=list)
    correlation_id: str | None = None


class ErrorResponse(BaseModel):
    erro: ErrorBody


class LLMUnavailableError(Exception):
    """O provedor de LLM está indisponível, lento, sem cota ou retornou resposta inválida."""


def corpo_erro(
    codigo: CodigoErro, mensagem: str, detalhes: list[ErrorDetail] | None = None
) -> dict[str, object]:
    return ErrorResponse(
        erro=ErrorBody(
            codigo=codigo,
            mensagem=mensagem,
            detalhes=detalhes or [],
            correlation_id=obter_correlation_id(),
        )
    ).model_dump(mode="json")


def _campo(loc: tuple[int | str, ...]) -> str:
    partes = [str(p) for p in loc if p not in ("body", "query", "path", "header")]
    return ".".join(partes) or "corpo"


_PROBLEMAS = {
    "missing": "obrigatório",
    "string_too_short": "muito curto (mínimo 1 caractere)",
    "string_too_long": "muito longo",
    "extra_forbidden": "campo não permitido",
    "json_invalid": "JSON inválido",
}


def register_exception_handlers(app: FastAPI) -> None:
    """Registra handlers que convertem exceções no ErrorResponse padronizado."""

    @app.exception_handler(RequestValidationError)
    async def _validacao(_: Request, exc: RequestValidationError) -> JSONResponse:
        detalhes = [
            ErrorDetail(
                campo=_campo(tuple(e.get("loc", ()))),
                problema=_PROBLEMAS.get(str(e.get("type")), str(e.get("msg", "inválido"))),
            )
            for e in exc.errors()
        ]
        mensagem = "Dados de entrada inválidos."
        if detalhes:
            mensagem = (
                f"Dados de entrada inválidos: campo '{detalhes[0].campo}' {detalhes[0].problema}."
            )
        return JSONResponse(
            status_code=422, content=corpo_erro(CodigoErro.VALIDATION_ERROR, mensagem, detalhes)
        )

    @app.exception_handler(LLMUnavailableError)
    async def _llm(_: Request, exc: LLMUnavailableError) -> JSONResponse:
        logger.error("LLM indisponível", extra={"erro": str(exc)})
        return JSONResponse(
            status_code=503,
            content=corpo_erro(
                CodigoErro.LLM_UNAVAILABLE,
                "O serviço de IA está temporariamente indisponível. Tente novamente em instantes.",
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        codigo = (
            CodigoErro.INTERNAL_ERROR if exc.status_code >= 500 else CodigoErro.VALIDATION_ERROR
        )
        if exc.status_code == 413:
            codigo = CodigoErro.PAYLOAD_TOO_LARGE
        return JSONResponse(
            status_code=exc.status_code, content=corpo_erro(codigo, str(exc.detail))
        )

    @app.exception_handler(Exception)
    async def _generico(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Erro inesperado")
        return JSONResponse(
            status_code=500,
            content=corpo_erro(CodigoErro.INTERNAL_ERROR, "Erro interno inesperado."),
        )


RESPOSTAS_ERRO_OPENAPI: dict[int | str, dict[str, object]] = {
    413: {"model": ErrorResponse, "description": "Corpo da requisição maior que 16 KB"},
    422: {"model": ErrorResponse, "description": "Dados de entrada inválidos"},
    500: {"model": ErrorResponse, "description": "Erro interno"},
}
