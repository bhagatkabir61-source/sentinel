"""Settings shared by all Sentinel services.

Values come from ``SENTINEL_*`` environment variables (and a local ``.env`` file).
A missing or invalid value raises ``pydantic.ValidationError`` when ``Settings()``
is created, so a misconfigured service stops at startup instead of failing later.
"""

from typing import Literal

from pydantic import Field, PostgresDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["local", "docker", "test", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
LogFormat = Literal["json", "console"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SENTINEL_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: Environment = "local"
    log_level: LogLevel = "INFO"
    log_format: LogFormat = "console"
    # repr=False keeps the password out of reprs, tracebacks and logs.
    database_url: PostgresDsn = Field(repr=False)

    @field_validator("log_level", mode="before")
    @classmethod
    def _upper_log_level(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value
