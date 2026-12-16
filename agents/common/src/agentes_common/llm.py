"""Camada de acesso ao LLM (OpenAI) encapsulada e substituível por um fake em testes."""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Callable
from typing import Any, Protocol, TypeVar

import openai
from openai import AsyncOpenAI
from pydantic import BaseModel, ValidationError

from agentes_common.config import Settings
from agentes_common.errors import LLMUnavailableError

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class LLMClient(Protocol):
    """Contrato mínimo do cliente de LLM usado pelos agentes."""

    async def gerar_texto(self, instrucoes: str, entrada: str) -> str: ...

    async def gerar_estruturado(self, instrucoes: str, entrada: str, schema: type[T]) -> T: ...


class OpenAILLMClient:
    """Cliente da OpenAI (Responses API) com timeout, retry com backoff e erros normalizados."""

    def __init__(self, settings: Settings, client: AsyncOpenAI | None = None) -> None:
        self._modelo = settings.openai_model
        chave = settings.openai_api_key.get_secret_value() if settings.openai_api_key else None
        self._client = client or AsyncOpenAI(
            api_key=chave,
            timeout=settings.openai_timeout_seconds,
            max_retries=settings.openai_max_retries,
        )

    def _registrar(self, inicio: float, status: str, resposta: Any = None) -> None:
        uso = getattr(resposta, "usage", None)
        logger.info(
            "chamada_openai",
            extra={
                "model": self._modelo,
                "latency_ms": int((time.perf_counter() - inicio) * 1000),
                "input_tokens": getattr(uso, "input_tokens", None),
                "output_tokens": getattr(uso, "output_tokens", None),
                "status": status,
            },
        )

    async def gerar_texto(self, instrucoes: str, entrada: str) -> str:
        inicio = time.perf_counter()
        try:
            resposta = await self._client.responses.create(
                model=self._modelo, instructions=instrucoes, input=entrada
            )
        except openai.OpenAIError as exc:
            self._registrar(inicio, f"erro:{type(exc).__name__}")
            raise LLMUnavailableError(type(exc).__name__) from exc
        self._registrar(inicio, "ok", resposta)
        texto = (resposta.output_text or "").strip()
        if not texto:
            raise LLMUnavailableError("resposta vazia do modelo")
        return texto

    async def gerar_estruturado(self, instrucoes: str, entrada: str, schema: type[T]) -> T:
        inicio = time.perf_counter()
        try:
            resposta = await self._client.responses.parse(
                model=self._modelo, instructions=instrucoes, input=entrada, text_format=schema
            )
        except (openai.OpenAIError, ValidationError) as exc:
            self._registrar(inicio, f"erro:{type(exc).__name__}")
            raise LLMUnavailableError(type(exc).__name__) from exc
        self._registrar(inicio, "ok", resposta)
        parsed = resposta.output_parsed
        if parsed is None:
            raise LLMUnavailableError("o modelo não retornou saída estruturada")
        return parsed


# --------------------------------------------------------------------------------------
# Fake determinístico para testes e demonstração sem custo (LLM_MODE=fake)
# --------------------------------------------------------------------------------------

_PALAVRAS_SEGURANCA = (
    "senha",
    "segurança",
    "seguranca",
    "criptograf",
    "phishing",
    "suspeito",
    "invad",
    "hacker",
    "2fa",
    "dois fatores",
    "lgpd",
    "vulnerab",
    "ataque",
    "malware",
    "vírus",
)
_PALAVRAS_COMERCIAL = (
    "preço",
    "preco",
    "custa",
    "plano",
    "contratar",
    "contrato",
    "licen",
    "demonstra",
    "proposta",
    "comprar",
    "adquirir",
    "orçamento",
    "orcamento",
    "assinatura",
    "vendas",
)
_PALAVRAS_FORA = ("receita", "bolo", "futebol", "novela", "horóscopo", "horoscopo", "piada")

_ID_ESPECIALISTA = {"seguranca": "especialista-seguranca", "comercial": "especialista-comercial"}


def classificar_por_palavras(texto: str) -> list[str]:
    """Heurística simples usada pelo fake para escolher categorias."""
    t = texto.lower()
    categorias = []
    if any(p in t for p in _PALAVRAS_SEGURANCA):
        categorias.append("seguranca")
    if any(p in t for p in _PALAVRAS_COMERCIAL):
        categorias.append("comercial")
    if not categorias:
        categorias = (
            ["fora_de_escopo"] if any(p in t for p in _PALAVRAS_FORA) else ["suporte_geral"]
        )
    return categorias


def _extrair_nome(entrada: str) -> str:
    m = re.search(r"Nome do usuário:\s*(.+)", entrada)
    return m.group(1).strip() if m else "cliente"


Responder = Callable[[str, str, type[BaseModel] | None], Any]


class FakeLLMClient:
    """LLM simulado. Por padrão usa heurísticas por palavra-chave; aceita `responder` customizado.

    - `falhar=True` faz toda chamada levantar `LLMUnavailableError`.
    - `chamadas` registra (instrucoes, entrada, schema) para asserções em testes.
    """

    def __init__(self, responder: Responder | None = None, falhar: bool = False) -> None:
        self._responder = responder
        self.falhar = falhar
        self.chamadas: list[tuple[str, str, type[BaseModel] | None]] = []

    def _payload_padrao(self, instrucoes: str, entrada: str, schema: type[BaseModel] | None) -> Any:
        nome = _extrair_nome(entrada)
        campos = set(schema.model_fields) if schema else set()
        if {"categorias", "especialistas"} <= campos:
            pergunta = entrada.split("<<<PERGUNTA_USUARIO>>>")[-1]
            categorias = classificar_por_palavras(pergunta)
            especialistas = [
                _ID_ESPECIALISTA[c]
                for c in categorias
                if c in _ID_ESPECIALISTA and _ID_ESPECIALISTA[c] in instrucoes
            ]
            return {
                "categorias": categorias,
                "especialistas": especialistas,
                "justificativa": "classificação simulada por palavras-chave",
            }
        if "dentro_do_dominio" in campos:
            return {
                "resposta": f"Olá, {nome}! [resposta simulada do especialista] Segue a orientação "
                "solicitada sobre o tema da sua pergunta.",
                "proximos_passos": ["Fale com nossa equipe para mais detalhes."],
                "dentro_do_dominio": True,
            }
        if "resposta" in campos:
            pergunta = entrada.split("<<<PERGUNTA_USUARIO>>>")[-1]
            fora = "fora_de_escopo" in classificar_por_palavras(pergunta)
            texto = (
                f"Olá, {nome}! Este canal atende apenas assuntos da TechNova Soluções em TI."
                if fora
                else f"Olá, {nome}! [resposta simulada] Para abrir um chamado acesse o portal "
                "de suporte da TechNova."
            )
            return {"resposta": texto, "proximos_passos": ["Acesse o portal de suporte."]}
        return f"Olá, {nome}! [resposta simulada]"

    async def _executar(self, instrucoes: str, entrada: str, schema: type[BaseModel] | None) -> Any:
        self.chamadas.append((instrucoes, entrada, schema))
        if self.falhar:
            raise LLMUnavailableError("falha simulada")
        if self._responder is not None:
            return self._responder(instrucoes, entrada, schema)
        return self._payload_padrao(instrucoes, entrada, schema)

    async def gerar_texto(self, instrucoes: str, entrada: str) -> str:
        return str(await self._executar(instrucoes, entrada, None))

    async def gerar_estruturado(self, instrucoes: str, entrada: str, schema: type[T]) -> T:
        resultado = await self._executar(instrucoes, entrada, schema)
        if isinstance(resultado, Exception):
            raise resultado
        if isinstance(resultado, schema):
            return resultado
        try:
            return schema.model_validate(resultado)
        except ValidationError as exc:
            raise LLMUnavailableError("saída simulada inválida") from exc


def criar_llm_client(settings: Settings) -> LLMClient:
    """Fábrica: `LLM_MODE=fake` → FakeLLMClient; caso contrário OpenAILLMClient."""
    if settings.llm_mode == "fake":
        logger.warning("LLM_MODE=fake: usando respostas simuladas")
        return FakeLLMClient()
    return OpenAILLMClient(settings)
