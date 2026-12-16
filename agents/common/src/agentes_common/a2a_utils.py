"""Helpers para construir e ler objetos do protocolo A2A v1.0 (a2a-sdk 1.4.x)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

from a2a.helpers.proto_helpers import get_data_parts, get_text_parts, new_data_part, new_text_part
from a2a.types import Message, Part, Role, Task, TaskState

PROTOCOLO_A2A = "1.0"


def construir_mensagem_usuario(
    pergunta: str,
    nome_usuario: str,
    categoria: str,
    correlation_id: str,
) -> Message:
    """Mensagem ROLE_USER com a pergunta em texto e metadados de rastreio."""
    msg = Message(
        role=Role.ROLE_USER,
        message_id=str(uuid.uuid4()),
        context_id=correlation_id,
        parts=[new_text_part(pergunta)],
    )
    msg.metadata.update(
        {
            "correlationId": correlation_id,
            "nomeUsuario": nome_usuario,
            "categoria": categoria,
        }
    )
    return msg


def construir_partes_resposta(
    agente: str, resposta: str, proximos_passos: list[str], dentro_do_dominio: bool
) -> list[Part]:
    """Partes do artifact de resposta: texto + dados estruturados."""
    return [
        new_text_part(resposta),
        new_data_part(
            {
                "agente": agente,
                "resposta": resposta,
                "proximos_passos": proximos_passos,
                "dentro_do_dominio": dentro_do_dominio,
            },
            "application/json",
        ),
    ]


@dataclass
class ResultadoTarefa:
    """Resultado extraído de uma Task A2A."""

    concluida: bool
    estado: str
    resposta: str = ""
    proximos_passos: list[str] = field(default_factory=list)
    dentro_do_dominio: bool = True
    erro: str | None = None


def extrair_resultado(task: Task) -> ResultadoTarefa:
    """Lê a Task: prioriza a parte `data` do artifact; usa texto como fallback."""
    estado = TaskState.Name(task.status.state)
    if task.status.state != TaskState.TASK_STATE_COMPLETED:
        detalhe = " ".join(get_text_parts(task.status.message.parts)) or estado
        return ResultadoTarefa(concluida=False, estado=estado, erro=detalhe)
    dados: dict[str, Any] | None = None
    textos: list[str] = []
    for artifact in task.artifacts:
        for d in get_data_parts(artifact.parts):
            if isinstance(d, dict) and "resposta" in d:
                dados = d
        textos.extend(get_text_parts(artifact.parts))
    if dados is not None:
        return ResultadoTarefa(
            concluida=True,
            estado=estado,
            resposta=str(dados.get("resposta", "")),
            proximos_passos=[str(p) for p in dados.get("proximos_passos", []) or []],
            dentro_do_dominio=bool(dados.get("dentro_do_dominio", True)),
        )
    texto = "\n".join(textos).strip()
    if not texto:
        return ResultadoTarefa(concluida=False, estado=estado, erro="Task sem conteúdo")
    return ResultadoTarefa(concluida=True, estado=estado, resposta=texto)
