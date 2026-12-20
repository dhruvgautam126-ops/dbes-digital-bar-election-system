"""Application configuration loaded from environment variables or local .env file.

No credentials or production secrets are hardcoded in source control.
"""

from functools import lru_cache
from pathlib import Path
import secrets
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_EPHEMERAL_DEV_JWT = secrets.token_urlsafe(48)


class Settings(BaseSettings):
    """Environment-driven DBES backend settings."""

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parents[2] / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    dbes_app_name: str = "Digital Bar Election System (DBES)"
    dbes_environment: str = "development_demo"
    dbes_demo_banner_enabled: bool = True
    dbes_allow_live_voting: bool = False

    dbes_api_host: str = "127.0.0.1"
    dbes_api_port: int = 8000
    dbes_cors_origins: str = (
        "http://127.0.0.1:3001,http://localhost:3001,"
        "http://127.0.0.1:3002,http://localhost:3002,"
        "http://127.0.0.1:3003,http://localhost:3003,"
        "http://127.0.0.1:3004,http://localhost:3004"
    )

    dbes_database_url: str = Field(
        default="postgresql+psycopg://dbes_app@127.0.0.1:55432/dbes_demo"
    )
    dbes_db_pool_size: int = 10
    dbes_db_max_overflow: int = 20
    dbes_jwt_secret_key: str = Field(default_factory=lambda: _EPHEMERAL_DEV_JWT)
    dbes_jwt_algorithm: str = "HS256"
    dbes_access_token_expire_minutes: int = 30
    dbes_refresh_token_expire_hours: int = 12
    dbes_mfa_issuer: str = "DBES-Local-Demo"

    dbes_login_max_attempts: int = 5
    dbes_login_lockout_minutes: int = 15
    dbes_rate_limit_per_minute: int = 240

    dbes_demo_storage_dir: str = str(Path(__file__).resolve().parents[1] / "demo_storage")
    dbes_max_upload_size_mb: int = 5

    @field_validator("dbes_allow_live_voting")
    @classmethod
    def forbid_live_voting(cls, value: bool) -> bool:
        """Live ballot casting is strictly out of scope and prohibited."""
        if value:
            raise ValueError(
                "DBES_ALLOW_LIVE_VOTING cannot be enabled: live voting is prohibited in DBES scope."
            )
        return False

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.dbes_cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
