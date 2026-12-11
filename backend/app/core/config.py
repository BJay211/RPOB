from functools import lru_cache

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "School Results Management System"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "postgresql+psycopg://school:school_dev_only@localhost:5432/school_results"
    frontend_origins: str = "http://localhost:5173"
    secret_key: SecretStr = Field(default=SecretStr("development-only-change-me"))
    session_cookie_secure: bool = False
    upload_max_bytes: int = 10 * 1024 * 1024
    upload_directory: str = "uploads"

    @model_validator(mode="after")
    def require_production_secret(self):
        if self.app_env == "production" and self.secret_key.get_secret_value() in (
            "development-only-change-me",
            "replace-with-a-long-random-value",
        ):
            raise ValueError("Set a unique SECRET_KEY before starting in production")
        return self

    @property
    def cors_origins(self) -> list[str]:
        origins = [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]
        if self.app_env == "development":
            origins.extend(("http://localhost:5173", "http://127.0.0.1:5173"))
        return list(dict.fromkeys(origins))


@lru_cache
def get_settings() -> Settings:
    return Settings()
