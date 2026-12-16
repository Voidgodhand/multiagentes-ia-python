"""T066 — RegistroAgentes: descoberta resiliente, TTL e redescoberta."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from orquestrador.a2a.registry import RegistroAgentes
from orquestrador.models import TipoAgente

CONTRATOS = Path(__file__).resolve().parents[4] / "specs/001-atendimento-multiagentes-a2a/contracts"
URL = "http://seg.test"


def _card() -> dict[str, Any]:
    card: dict[str, Any] = json.loads((CONTRATOS / "agent-card-seguranca.json").read_text("utf-8"))
    card["supportedInterfaces"][0]["url"] = f"{URL}/a2a"
    return card


@pytest.fixture
def mock() -> Any:
    with respx.mock(assert_all_called=False) as m:
        yield m


async def test_card_inacessivel_no_boot_nao_quebra(mock: Any) -> None:
    mock.get(f"{URL}/.well-known/agent-card.json").mock(side_effect=httpx.ConnectError("x"))
    async with httpx.AsyncClient() as http:
        reg = RegistroAgentes([("especialista-seguranca", URL)], http, retentativa_segundos=60)
        await reg.carregar_todos()
        assert reg.estado() == {"especialista-seguranca": "indisponivel"}
        assert await reg.disponiveis() == []


async def test_card_invalido_marca_indisponivel(mock: Any) -> None:
    mock.get(f"{URL}/.well-known/agent-card.json").mock(
        return_value=httpx.Response(200, json={"name": "sem skills"})
    )
    async with httpx.AsyncClient() as http:
        reg = RegistroAgentes([("especialista-seguranca", URL)], http)
        await reg.carregar_todos()
        assert reg.estado()["especialista-seguranca"] == "indisponivel"


async def test_especialista_que_volta_e_redescoberto(mock: Any) -> None:
    rota = mock.get(f"{URL}/.well-known/agent-card.json")
    rota.mock(side_effect=httpx.ConnectError("x"))
    async with httpx.AsyncClient() as http:
        reg = RegistroAgentes([("especialista-seguranca", URL)], http, retentativa_segundos=0)
        await reg.carregar_todos()
        rota.mock(return_value=httpx.Response(200, json=_card()))
        disponiveis = await reg.disponiveis()
        assert [e.id for e in disponiveis] == ["especialista-seguranca"]
        assert disponiveis[0].tipo == TipoAgente.ESPECIALISTA_SEGURANCA


async def test_recarga_apos_ttl(mock: Any) -> None:
    rota = mock.get(f"{URL}/.well-known/agent-card.json")
    rota.mock(return_value=httpx.Response(200, json=_card()))
    async with httpx.AsyncClient() as http:
        reg = RegistroAgentes([("especialista-seguranca", URL)], http, ttl_segundos=1000)
        await reg.carregar_todos()
        await reg.disponiveis()
        assert rota.call_count == 1  # dentro do TTL: usa cache
        reg._ttl = 0
        await reg.disponiveis()
        assert rota.call_count == 2


async def test_resumo_de_habilidades(mock: Any) -> None:
    mock.get(f"{URL}/.well-known/agent-card.json").mock(
        return_value=httpx.Response(200, json=_card())
    )
    async with httpx.AsyncClient() as http:
        reg = RegistroAgentes([(None, URL)], http)
        await reg.carregar_todos()
        esp = (await reg.disponiveis())[0]
        resumo = esp.resumo_habilidades()
        assert esp.id == "especialista-em-seguranca-da-informacao"  # id derivado do card
        assert esp.tipo == TipoAgente.ESPECIALISTA_SEGURANCA
        for trecho in ("Proteção de dados", "lgpd", "Os dados do sistema são criptografados?"):
            assert trecho in resumo
        assert esp.url_a2a == f"{URL}/a2a"
