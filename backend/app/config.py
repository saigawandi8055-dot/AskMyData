"""Application configuration loaded exclusively from environment variables."""

from __future__ import annotations

import secrets
import warnings
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDER_SECRETS = {
    "",
    "change-me",
    "change-me-to-a-long-random-string-in-production",
    "replace-with-random-secret",
    "your-secret-key",
    "dev-secret",
    "secret",
}

_PLACEHOLDER_MODEL_MARKERS = ("your-", "another_", "_id_", "placeholder", "example", "replace-", "change-me")


def is_placeholder_value(val: str) -> bool:
    low = val.strip().lower()
    if not low:
        return True
    if low in _PLACEHOLDER_SECRETS:
        return True
    return any(marker in low for marker in _PLACEHOLDER_MODEL_MARKERS)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # Keep all app settings in the repository-root .env, regardless of the
        # directory used to start the backend.
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    def __init__(self, **values):
        # Root is canonical. Existing backend-only setups remain usable; never
        # combine two files and silently mix credentials/models.
        if "_env_file" not in values:
            root = Path(__file__).resolve().parents[2] / ".env"
            legacy = root.parent / "backend" / ".env"
            if root.exists() and legacy.exists():
                warnings.warn("Both root and backend .env exist; using root only.", RuntimeWarning, stacklevel=2)
            elif not root.exists() and legacy.exists():
                warnings.warn("Using legacy backend/.env; move it to the project root when convenient.", RuntimeWarning, stacklevel=2)
                root = legacy
            values["_env_file"] = root
        super().__init__(**values)

    # App
    app_name: str = "AskMyData"
    app_env: str = "development"
    api_prefix: str = "/api/v1"
    app_base_url: str = "http://localhost:3000"
    secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    session_secret: str = ""
    auth_secret: str = ""
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    session_cookie_name: str = "askmydata_session"
    session_cookie_secure: bool = False
    session_cookie_samesite: str = "lax"
    auth_enabled: bool = True
    auth_rate_limit_rpm: int = 15
    google_client_id: str = ""

    # LLM Provider: Gemini only (environment variables only — no hardcoded model names or keys)
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = ""
    gemini_fallback_model: str = ""
    gemini_fallback_model_2: str = ""
    gemini_max_retries: int = 3
    gemini_timeout_seconds: float = 18.0
    llm_startup_check: bool = False
    llm_auto_recovery: bool = True
    llm_circuit_failure_threshold: int = 2
    llm_circuit_cooldown_seconds: float = 60.0
    llm_queue_max_wait_seconds: float = 0.0
    llm_rpm_per_model: int = 15
    llm_daily_quota_per_model: int = 100
    llm_prompt_max_chars: int = 12_000

    # Storage & upload limits
    demo_mode: bool = False
    data_dir: Path = Path("./data")
    max_upload_size_mb: int = 10
    max_upload_rows: int = 100_000
    max_upload_files: int = 10
    study_max_upload_size_mb: int = 15
    study_max_pages: int = 80
    study_max_chars: int = 120_000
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
    daily_call_cap: int | None = None
    daily_llm_call_cap_per_session: int = 100

    @field_validator("llm_provider")
    @classmethod
    def normalize_provider(cls, value: str) -> str:
        return value.strip().lower() or "gemini"

    @property
    def effective_daily_call_cap(self) -> int:
        if self.daily_call_cap is not None and self.daily_call_cap > 0:
            return self.daily_call_cap
        return self.daily_llm_call_cap_per_session

    @property
    def effective_secret_key(self) -> str:
        for candidate in (self.session_secret, self.auth_secret, self.secret_key):
            val = candidate.strip()
            if val and val.lower() not in _PLACEHOLDER_SECRETS:
                return val
        return self.secret_key

    def validate_production_secrets(self) -> None:
        """Refuse to start in non-development mode if secrets still have placeholder values."""
        if self.app_env.strip().lower() in {"development", "dev", "test"}:
            return
        for env_name, val in (
            ("SESSION_SECRET", self.session_secret),
            ("AUTH_SECRET", self.auth_secret),
        ):
            if val.strip() and val.strip().lower() in _PLACEHOLDER_SECRETS:
                raise RuntimeError(
                    f"Refusing to start in {self.app_env} mode: {env_name} is set to a placeholder value."
                )
        chosen = (self.session_secret or self.auth_secret or self.secret_key).strip().lower()
        if chosen in _PLACEHOLDER_SECRETS:
            raise RuntimeError(
                f"Refusing to start in {self.app_env} mode: SESSION_SECRET / AUTH_SECRET / SECRET_KEY "
                "must be set to a strong random value."
            )

    def has_placeholder_secret(self) -> bool:
        chosen = (self.session_secret or self.auth_secret or self.secret_key).strip().lower()
        return chosen in _PLACEHOLDER_SECRETS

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
    def configured_gemini_models(self) -> list[tuple[str, str]]:
        """Return list of (role, model_id) for all non-placeholder configured Gemini models."""
        items: list[tuple[str, str]] = []
        for role, raw in (
            ("primary", self.gemini_model),
            ("fallback", self.gemini_fallback_model),
            ("fallback_2", self.gemini_fallback_model_2),
        ):
            val = raw.strip()
            if val and not is_placeholder_value(val):
                items.append((role, val))
        return items

    @property
    def llm_configured(self) -> bool:
        key = self.gemini_api_key.strip()
        return bool(key and not is_placeholder_value(key) and self.configured_gemini_models)

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.datasets_dir.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_dirs()
    return settings
