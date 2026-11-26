"""Runtime configuration, read from environment variables (prefix ENGINE_) or a local .env file."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ENGINE_", env_file=".env", extra="ignore")

    env: Literal["development", "production"] = "development"
    api_key: SecretStr | None = None
    host: str = "127.0.0.1"
    port: int = 8085
    max_request_bytes: int = Field(default=2 * 1024 * 1024, ge=1024)
    enable_docs: bool | None = None
    log_level: str = "INFO"

    @property
    def is_development(self) -> bool:
        return self.env == "development"

    @property
    def auth_configured(self) -> bool:
        return bool(self.api_key and self.api_key.get_secret_value().strip())

    @property
    def docs_enabled(self) -> bool:
        return self.is_development if self.enable_docs is None else self.enable_docs


@lru_cache
def get_settings() -> Settings:
    return Settings()
