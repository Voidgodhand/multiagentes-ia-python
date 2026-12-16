"""Modelos de dados do orquestrador (ver specs/.../data-model.md)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_NOME = 100
MAX_PERGUNTA = 2000


class Categoria(StrEnum):
    SUPORTE_GERAL = "suporte_geral"
    SEGURANCA = "seguranca"
    COMERCIAL = "comercial"
    FORA_DE_ESCOPO = "fora_de_escopo"


class TipoAgente(StrEnum):
    ORQUESTRADOR = "orquestrador"
    ESPECIALISTA_SEGURANCA = "especialista_seguranca"
    ESPECIALISTA_COMERCIAL = "especialista_comercial"


class StatusAtendimento(StrEnum):
    SUCESSO = "sucesso"
    PARCIAL = "parcial"
    ERRO = "erro"


# Categoria de domínio ↔ tipo de especialista que a atende.
TIPO_POR_CATEGORIA: dict[Categoria, TipoAgente] = {
    Categoria.SEGURANCA: TipoAgente.ESPECIALISTA_SEGURANCA,
    Categoria.COMERCIAL: TipoAgente.ESPECIALISTA_COMERCIAL,
}

NOME_PADRAO_POR_TIPO: dict[TipoAgente, str] = {
    TipoAgente.ORQUESTRADOR: "Orquestrador de Atendimento",
    TipoAgente.ESPECIALISTA_SEGURANCA: "Especialista em Segurança da Informação",
    TipoAgente.ESPECIALISTA_COMERCIAL: "Especialista Comercial",
}


def _sem_controle(valor: str, permitir_quebra: bool) -> str:
    valor = valor.strip()
    for ch in valor:
        if ord(ch) < 32 and not (permitir_quebra and ch in "\n\r\t"):
            raise ValueError("contém caracteres de controle")
    return valor


class SolicitacaoAtendimento(BaseModel):
    """Entrada do POST /api/v1/atendimentos."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [{"nome_usuario": "Maria", "pergunta": "Como abro um chamado de suporte?"}]
        },
    )

    nome_usuario: str = Field(
        min_length=1, max_length=MAX_NOME, description="Nome do usuário (1–100 caracteres)"
    )
    pergunta: str = Field(
        min_length=1, max_length=MAX_PERGUNTA, description="Pergunta (1–2000 caracteres)"
    )

    @field_validator("nome_usuario", mode="before")
    @classmethod
    def _v_nome(cls, v: object) -> object:
        return _sem_controle(v, permitir_quebra=False) if isinstance(v, str) else v

    @field_validator("pergunta", mode="before")
    @classmethod
    def _v_pergunta(cls, v: object) -> object:
        return _sem_controle(v, permitir_quebra=True) if isinstance(v, str) else v


class AgenteResponsavel(BaseModel):
    id: str = Field(examples=["especialista-seguranca"])
    nome: str = Field(examples=["Especialista em Segurança da Informação"])
    tipo: TipoAgente


AGENTE_ORQUESTRADOR = AgenteResponsavel(
    id="orquestrador",
    nome=NOME_PADRAO_POR_TIPO[TipoAgente.ORQUESTRADOR],
    tipo=TipoAgente.ORQUESTRADOR,
)


class RespostaAtendimento(BaseModel):
    """Resposta estruturada do orquestrador (FR-007)."""

    id_atendimento: UUID
    nome_usuario: str
    pergunta: str
    categorias: list[Categoria] = Field(min_length=1)
    agentes_responsaveis: list[AgenteResponsavel] = Field(min_length=1)
    resposta: str
    proximos_passos: list[str]
    status: StatusAtendimento
    avisos: list[str]
    correlation_id: str
    criado_em: datetime
    duracao_ms: int = Field(ge=0)


class DecisaoRoteamento(BaseModel):
    """Saída estruturada da classificação via LLM (uso interno)."""

    categorias: list[Categoria] = Field(min_length=1)
    especialistas: list[str]
    justificativa: str

    @model_validator(mode="after")
    def _fora_de_escopo_exclusivo(self) -> DecisaoRoteamento:
        if Categoria.FORA_DE_ESCOPO in self.categorias and len(self.categorias) > 1:
            self.categorias = [c for c in self.categorias if c != Categoria.FORA_DE_ESCOPO]
        return self


class SaidaLLMResposta(BaseModel):
    """Saída estruturada pedida ao LLM para respostas de suporte e consolidação."""

    resposta: str
    proximos_passos: list[str]
