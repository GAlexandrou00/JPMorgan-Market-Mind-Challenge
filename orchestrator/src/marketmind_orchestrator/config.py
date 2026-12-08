"""Typed environment configuration; loading creates no files or connections."""

from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from marketmind_orchestrator.errors import MarketMindError

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Environment overrides defaults; relative paths resolve from the current directory."""

    model_config = SettingsConfigDict(
        extra="ignore", env_ignore_empty=True, populate_by_name=True
    )

    openai_api_key: SecretStr | None = Field(default=None, repr=False)
    forecasting_repo: Path = Field(
        default=PROJECT_ROOT / ".state" / "research-workspace",
        validation_alias="MARKETMIND_FORECASTING_REPO",
    )
    forecast_branch: str = Field(
        default="main", validation_alias="MARKETMIND_FORECAST_BRANCH"
    )
    forecast_remote: str = Field(
        default="origin", validation_alias="MARKETMIND_FORECAST_REMOTE"
    )
    implementation_runtime_root: Path | None = Field(
        default=None, validation_alias="MARKETMIND_IMPLEMENTATION_RUNTIME_ROOT"
    )
    codex_executable: str = Field(
        default="codex", validation_alias="MARKETMIND_CODEX_EXECUTABLE"
    )
    codex_model: str | None = Field(
        default=None, validation_alias="MARKETMIND_CODEX_MODEL"
    )
    codex_timeout_seconds: float = Field(
        default=1800,
        gt=0,
        le=86400,
        validation_alias="MARKETMIND_CODEX_TIMEOUT_SECONDS",
    )
    implementation_max_file_bytes: int = Field(
        default=32_000_000,
        gt=0,
        validation_alias="MARKETMIND_IMPLEMENTATION_MAX_FILE_BYTES",
    )
    retain_failed_implementation_workspaces: bool = Field(
        default=False,
        validation_alias="MARKETMIND_RETAIN_FAILED_IMPLEMENTATION_WORKSPACES",
    )
    state_db: Path = Field(
        default=PROJECT_ROOT / ".state" / "orchestrator.sqlite3",
        validation_alias="MARKETMIND_STATE_DB",
    )
    app_root: Path = Field(default=PROJECT_ROOT, validation_alias="MARKETMIND_APP_ROOT")
    session_db: Path | None = Field(
        default=None, validation_alias="MARKETMIND_SESSION_DB"
    )
    forecast_python: Path | None = Field(
        default=None, validation_alias="MARKETMIND_FORECAST_PYTHON"
    )
    agent_model: str | None = Field(
        default=None, validation_alias="MARKETMIND_AGENT_MODEL"
    )
    app_port: int = Field(
        default=8765, ge=1024, le=65535, validation_alias="MARKETMIND_APP_PORT"
    )
    monitoring_root: Path | None = Field(
        default=None, validation_alias="MARKETMIND_MONITORING_ROOT"
    )
    monitoring_deployment: Literal["LOCAL", "REMOTE"] = Field(
        default="LOCAL", validation_alias="MARKETMIND_MONITORING_DEPLOYMENT"
    )
    monitoring_credential_file: Path | None = Field(
        default=None, validation_alias="MARKETMIND_MONITORING_CREDENTIAL_FILE"
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO", validation_alias="MARKETMIND_LOG_LEVEL"
    )

    @field_validator(
        "forecasting_repo",
        "state_db",
        "app_root",
        "session_db",
        "monitoring_root",
        mode="after",
    )
    @classmethod
    def resolve_path(cls, value: Path | None) -> Path | None:
        return value.expanduser().resolve() if value is not None else None

    @field_validator("forecast_python", mode="after")
    @classmethod
    def interpreter_path(cls, value: Path | None) -> Path | None:
        # Resolving a venv's Python symlink selects the base interpreter and
        # loses the isolated dependencies. Preserve the executable entry point.
        return value.expanduser().absolute() if value is not None else None

    @field_validator("log_level", mode="before")
    @classmethod
    def normalize_level(cls, value: str) -> str:
        return value.upper()

    def require_api_key(self) -> str:
        """Called only by a future runtime that actually needs credentials."""
        if (
            self.openai_api_key is None
            or not self.openai_api_key.get_secret_value().strip()
        ):
            raise MarketMindError("OPENAI_API_KEY is required for agent execution")
        return self.openai_api_key.get_secret_value()


def load_settings(*, env_file: Path | None = PROJECT_ROOT / ".env") -> Settings:
    """Read optional local dotenv; pass None to disable dotenv loading."""
    return Settings(_env_file=env_file)
