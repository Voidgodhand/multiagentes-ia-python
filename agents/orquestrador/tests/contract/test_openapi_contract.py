"""T021 — OpenAPI gerado pelo orquestrador vs. contracts/orchestrator-openapi.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

CONTRATOS = (
    Path(__file__).resolve().parents[4] / "specs" / "001-atendimento-multiagentes-a2a" / "contracts"
)


def _contrato() -> dict[str, Any]:
    dados: dict[str, Any] = yaml.safe_load(
        (CONTRATOS / "orchestrator-openapi.yaml").read_text(encoding="utf-8")
    )
    return dados


def _resolver(spec: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in schema:
        nome = schema["$ref"].split("/")[-1]
        schema = spec["components"]["schemas"][nome]
    if "allOf" in schema and len(schema["allOf"]) == 1:
        return _resolver(spec, schema["allOf"][0])
    return schema


def _enum(spec: dict[str, Any], schema: dict[str, Any]) -> set[str]:
    return set(_resolver(spec, schema).get("enum", []))


def test_paths_do_contrato_existem(ambiente: Any) -> None:
    gerado = ambiente.client.get("/openapi.json").json()
    for path, ops in _contrato()["paths"].items():
        assert path in gerado["paths"], path
        for metodo in ops:
            assert metodo in gerado["paths"][path], f"{metodo.upper()} {path}"


def test_schemas_compativeis(ambiente: Any) -> None:
    gerado = ambiente.client.get("/openapi.json").json()
    contrato = _contrato()
    for nome in ("SolicitacaoAtendimento", "RespostaAtendimento", "ErrorResponse"):
        esperado = contrato["components"]["schemas"][nome]
        atual = gerado["components"]["schemas"][nome]
        assert set(esperado["required"]) <= set(atual.get("required", [])), nome
        assert set(esperado["properties"]) <= set(atual["properties"]), nome


def test_limites_e_enums(ambiente: Any) -> None:
    gerado = ambiente.client.get("/openapi.json").json()
    sol = gerado["components"]["schemas"]["SolicitacaoAtendimento"]
    assert sol["properties"]["nome_usuario"]["maxLength"] == 100
    assert sol["properties"]["pergunta"]["maxLength"] == 2000
    assert sol.get("additionalProperties") is False
    contrato = _contrato()
    resp_g = gerado["components"]["schemas"]["RespostaAtendimento"]["properties"]
    resp_c = contrato["components"]["schemas"]["RespostaAtendimento"]["properties"]
    assert _enum(gerado, resp_g["status"]) == _enum(contrato, resp_c["status"])
    assert _enum(gerado, resp_g["categorias"]["items"]) == _enum(
        contrato, resp_c["categorias"]["items"]
    )


def test_respostas_de_erro_documentadas(ambiente: Any) -> None:
    op = ambiente.client.get("/openapi.json").json()["paths"]["/api/v1/atendimentos"]["post"]
    for codigo in ("200", "413", "422", "500"):
        assert codigo in op["responses"], codigo
