"""Configuração do orquestrador."""

from __future__ import annotations

from pathlib import Path

from pydantic import Field

from agentes_common.config import Settings

DIR_PROMPTS_PADRAO = Path(__file__).resolve().parents[2] / "prompts"
DIR_CONHECIMENTO_PADRAO = Path(__file__).resolve().parents[2] / "knowledge"


class SettingsOrquestrador(Settings):
    agent_public_url: str = "http://localhost:8000"
    # CSV de URLs base; cada item pode ser "id=url" ou só "url".
    specialist_urls: str = (
        "especialista-seguranca=http://localhost:8001,especialista-comercial=http://localhost:8002"
    )
    specialist_timeout_seconds: float = Field(default=20.0, gt=0)
    agent_card_ttl_seconds: float = Field(default=300.0, gt=0)
    agent_card_retry_seconds: float = Field(default=10.0, ge=0)
    agent_card_timeout_seconds: float = Field(default=3.0, gt=0)
    prompts_dir: Path = DIR_PROMPTS_PADRAO
    knowledge_dir: Path = DIR_CONHECIMENTO_PADRAO

    def lista_especialistas(self) -> list[tuple[str | None, str]]:
        """Retorna pares (id opcional, url base)."""
        itens: list[tuple[str | None, str]] = []
        for bruto in self.specialist_urls.split(","):
            bruto = bruto.strip()
            if not bruto:
                continue
            if "=" in bruto and not bruto.startswith("http"):
                ident, _, url = bruto.partition("=")
                itens.append((ident.strip(), url.strip().rstrip("/")))
            else:
                itens.append((None, bruto.rstrip("/")))
        return itens
