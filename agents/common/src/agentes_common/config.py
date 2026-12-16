"""Configuração base compartilhada pelos 3 agentes (lida de variáveis de ambiente / .env)."""

from __future__ import annotations

from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações comuns. Cada agente estende esta classe."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    openai_api_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("OPENAI_API_KEY", "OPENAI_APIKEY", "openai_api_key"),
    )
    openai_model: str = "gpt-6-luna"
    openai_timeout_seconds: float = Field(default=30.0, gt=0)
    openai_max_retries: int = Field(default=2, ge=0)
    llm_mode: Literal["openai", "fake"] = "openai"
    log_level: str = "INFO"
    agent_public_url: str = "http://localhost:8000"
    agent_version: str = "1.0.0"
    max_body_bytes: int = 16 * 1024

    @model_validator(mode="after")
    def _exigir_chave(self) -> Settings:
        if self.llm_mode == "openai" and (
            self.openai_api_key is None or not self.openai_api_key.get_secret_value().strip()
        ):
            raise ValueError(
                "OPENAI_API_KEY (ou OPENAI_APIKEY) é obrigatória quando LLM_MODE=openai."
            )
        return self
