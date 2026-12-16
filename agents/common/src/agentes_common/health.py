"""Modelo do endpoint de saúde."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class HealthStatus(BaseModel):
    status: Literal["ok", "degradado"]
    agente: str
    versao: str
    dependencias: dict[str, Literal["ok", "indisponivel"]] | None = None
