"""Settings shared by the API and the worker, read from the environment or a local `.env` file."""

from functools import lru_cache
from typing import Literal, Self

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_DATABASE_URL = "postgresql://postgres:kyro-local-only@127.0.0.1:5432/postgres"
LOCAL_REDIS_URL = "redis://127.0.0.1:6379/0"


class Settings(BaseSettings):
    # Secrets are SecretStr, so printing or logging the settings never reveals them.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    environment: Literal["local", "staging", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: SecretStr = SecretStr(LOCAL_DATABASE_URL)
    redis_url: SecretStr = SecretStr(LOCAL_REDIS_URL)

    @model_validator(mode="after")
    def require_real_services_outside_local(self) -> Self:
        if self.environment != "local":
            for name, default in (
                ("database_url", LOCAL_DATABASE_URL),
                ("redis_url", LOCAL_REDIS_URL),
            ):
                if getattr(self, name).get_secret_value() == default:
                    raise ValueError(f"{name.upper()} must be set when ENVIRONMENT is not local")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
