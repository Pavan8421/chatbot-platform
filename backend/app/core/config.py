from functools import lru_cache
from ipaddress import ip_network
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Chatbot Platform"
    app_env: str = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    log_format: Literal["console", "json"] = "console"

    database_url: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/chatbot_platform"
    )
    database_connect_timeout_seconds: int = Field(default=5, gt=0)
    database_pool_timeout_seconds: float = Field(default=5.0, gt=0)
    database_statement_timeout_ms: int = Field(default=15_000, gt=0)
    redis_url: str = "redis://localhost:6379/0"
    redis_connect_timeout_seconds: float = Field(default=2.0, gt=0)
    redis_socket_timeout_seconds: float = Field(default=2.0, gt=0)

    jwt_secret_key: str = "change-me-to-a-long-random-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    openai_connect_timeout_seconds: float = Field(default=5.0, gt=0)
    openai_timeout_seconds: float = Field(default=60.0, gt=0)
    openai_max_retries: int = Field(default=2, ge=0)
    openai_retry_base_delay_seconds: float = Field(default=0.5, gt=0)
    openai_retry_max_delay_seconds: float = Field(default=5.0, gt=0)
    openai_retry_total_timeout_seconds: float = Field(default=65.0, gt=0)

    chat_history_limit: int = 20
    chat_rate_limit: int = Field(default=30, ge=0)
    chat_rate_window_seconds: int = Field(default=60, gt=0)

    upload_rate_limit: int = Field(default=20, ge=0)
    upload_rate_window_seconds: int = Field(default=60, gt=0)

    auth_login_rate_limit: int = Field(default=5, ge=0)
    auth_login_rate_window_seconds: int = Field(default=60, gt=0)
    auth_register_rate_limit: int = Field(default=3, ge=0)
    auth_register_rate_window_seconds: int = Field(default=300, gt=0)
    auth_refresh_rate_limit: int = Field(default=10, ge=0)
    auth_refresh_rate_window_seconds: int = Field(default=60, gt=0)

    trusted_proxy_cidrs: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def trusted_proxy_cidr_list(self) -> list[str]:
        return [
            cidr.strip()
            for cidr in self.trusted_proxy_cidrs.split(",")
            if cidr.strip()
        ]

    @field_validator("trusted_proxy_cidrs")
    @classmethod
    def validate_trusted_proxy_cidrs(cls, value: str) -> str:
        for cidr in value.split(","):
            if cidr.strip():
                ip_network(cidr.strip(), strict=False)
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
