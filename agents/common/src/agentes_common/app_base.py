"""Configuração comum das aplicações FastAPI dos agentes."""

from __future__ import annotations

from fastapi import FastAPI

from agentes_common.config import Settings
from agentes_common.errors import register_exception_handlers
from agentes_common.middleware import CorrelationIdMiddleware, LimiteCorpoMiddleware


def configurar_app(app: FastAPI, settings: Settings) -> None:
    """Middlewares (limite de corpo + correlação) e handlers de erro padronizados.

    Ordem: o middleware adicionado por último é o mais externo; a correlação deve envolver
    o limite de corpo para que o 413 também carregue o `correlation_id`.
    """
    register_exception_handlers(app)
    app.add_middleware(LimiteCorpoMiddleware, max_bytes=settings.max_body_bytes)
    app.add_middleware(CorrelationIdMiddleware)
