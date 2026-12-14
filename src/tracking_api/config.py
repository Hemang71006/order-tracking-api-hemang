"""Application settings loaded from environment variables and an optional .env file."""

from functools import lru_cache
from typing import Annotated

from pydantic import Field, PositiveFloat, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration values used by the Unified Order Tracking API."""

    # API_KEYS is provided as a comma-separated string, for example
    # "key-123,key-456". NoDecode lets the validator below split it.
    api_keys: Annotated[set[str], NoDecode] = Field(default_factory=lambda: {"key-123"})
    courier_timeout_seconds: PositiveFloat = 2.0
    # The shared secret used to verify the signature of courier webhooks.
    webhook_secret: str = Field(default="development-secret-change-me", min_length=1)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("api_keys", mode="before")
    @classmethod
    def split_api_keys(cls, value: object) -> set[str]:
        """Turn a comma-separated API_KEYS value into a set of valid keys."""
        if isinstance(value, str):
            raw_keys = value.split(",")
        elif isinstance(value, (list, tuple, set)):
            raw_keys = list(value)
        else:
            raise ValueError("API_KEYS must be a comma-separated list of keys")

        # Ignore empty entries such as a trailing comma.
        keys = {str(key).strip() for key in raw_keys if str(key).strip()}
        if not keys:
            raise ValueError("API_KEYS must contain at least one key")
        return keys


@lru_cache
def get_settings() -> Settings:
    """Return one cached Settings instance for the application."""
    return Settings()
