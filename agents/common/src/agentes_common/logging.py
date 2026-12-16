"""Logging estruturado em JSON com id de correlação propagado via contextvars."""

from __future__ import annotations

import json
import logging
import re
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)

_AGENTE = "agente"

_RESERVADOS = set(vars(logging.makeLogRecord({})).keys()) | {"message", "asctime"}

_PADROES_SENSIVEIS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"sk-[A-Za-z0-9_\-]{8,}"), "[CHAVE_REMOVIDA]"),
    (re.compile(r"(?i)\b(senha|password|pwd|token|secret)\s*[:=]\s*\S+"), r"\1=[REMOVIDO]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[CARTAO_REMOVIDO]"),
]


def mascarar_sensiveis(texto: str) -> str:
    """Remove padrões sensíveis (chaves de API, senhas, números de cartão) de um texto."""
    for padrao, substituto in _PADROES_SENSIVEIS:
        texto = padrao.sub(substituto, texto)
    return texto


def obter_correlation_id() -> str | None:
    return correlation_id_var.get()


class JsonFormatter(logging.Formatter):
    """Formata registros de log como uma linha JSON."""

    def format(self, record: logging.LogRecord) -> str:
        dados: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "agente": _AGENTE,
            "logger": record.name,
            "correlation_id": correlation_id_var.get(),
            "message": mascarar_sensiveis(record.getMessage()),
        }
        for chave, valor in record.__dict__.items():
            if chave not in _RESERVADOS and not chave.startswith("_"):
                dados[chave] = mascarar_sensiveis(valor) if isinstance(valor, str) else valor
        if record.exc_info:
            dados["exception"] = mascarar_sensiveis(self.formatException(record.exc_info))
        return json.dumps(dados, ensure_ascii=False, default=str)


def configure_logging(agente: str, level: str = "INFO") -> None:
    """Configura o logger raiz para emitir JSON em stdout."""
    global _AGENTE
    _AGENTE = agente
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    raiz = logging.getLogger()
    raiz.handlers = [handler]
    raiz.setLevel(level.upper())
    for nome in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        lg = logging.getLogger(nome)
        lg.handlers = []
        lg.propagate = True
    # Evita logar URLs/cabeçalhos de bibliotecas HTTP em nível INFO.
    for ruidoso in ("httpx", "httpx2", "httpcore", "openai", "a2a"):
        logging.getLogger(ruidoso).setLevel(logging.WARNING)
