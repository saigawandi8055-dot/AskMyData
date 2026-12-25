"""Application configuration loaded exclusively from environment variables."""

from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # App
    app_name: str = "AskMyData"
    app_env: str = "development"
    api_prefix: str = "/api/v1"
    app_base_url: str = "http://localhost:3000"
    secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    session_cookie_name: str = "askmydata_session"
    session_cookie_secure: bool = False
    session_cookie_samesite: str = "lax"
    auth_enabled: bool = True
    auth_rate_limit_rpm: int = 15
    google_client_id: str = ""

    # LLM Providers (environment variables only — no hardcoded model names or keys)
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = ""
    gemini_fallback_model: str = ""
    gemini_max_retries: int = 3
    gemini_timeout_seconds: float = 30.0

    openrouter_api_key: str = ""
    openrouter_model: str = ""
    openrouter_referer: str = "http://localhost:3000"
    openrouter_title: str = "AskMyData"

    groq_api_key: str = ""
    groq_model: str = ""

    # Storage & upload limits
    data_dir: Path = Path("./data")
    max_upload_size_mb: int = 10
    max_upload_rows: int = 100_000
    max_upload_files: int = 10
    study_max_upload_size_mb: int = 15
    dataset_ttl_hours: int = 24
    cleanup_interval_minutes: int = 15

    # SQL Safety
    sql_max_rows: int = 500
    sql_timeout_seconds: float = 5.0
    sql_progress_handler_steps: int = 10_000
    sql_max_repair_attempts: int = 2
    ambiguity_max_retries: int = 2

    # Rate limit & cost caps
    rate_limit_requests_per_minute: int = 30
    daily_llm_call_cap_per_session: int = 100

    @field_validator("llm_provider")
    @classmethod
    def normalize_provider(cls, value: str) -> str:
        return value.strip().lower()

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def study_max_upload_size_bytes(self) -> int:
        return self.study_max_upload_size_mb * 1024 * 1024

    @property
    def app_db_path(self) -> Path:
        return self.data_dir / "app_metadata.sqlite"

    @property
    def datasets_dir(self) -> Path:
        return self.data_dir / "datasets"

    @property
    def llm_configured(self) -> bool:
        if self.llm_provider == "groq":
            return bool(self.groq_api_key.strip() and self.groq_model.strip())
        has_gemini = bool(self.gemini_api_key.strip() and (self.gemini_model.strip() or self.gemini_fallback_model.strip()))
        has_openrouter = bool(
            self.openrouter_api_key.strip() and self.openrouter_model.strip().endswith(":free")
        )
        return has_gemini or has_openrouter

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.datasets_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
