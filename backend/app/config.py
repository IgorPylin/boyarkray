"""Environment configuration.

DATABASE_URL defaults to the Docker volume path sqlite:////data/boyarskiy.db.
COOKIE_SECURE should stay false only for HTTP testing (for example :8080).
When SMTP_HOST is empty, registration auto-verifies email; see routers/auth.py.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "sqlite:////data/boyarskiy.db"
    secret_key: str = "dev-insecure-change-me"
    admin_email: str | None = None
    admin_password: str | None = None

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    smtp_tls: bool = True

    public_prices_enabled: bool = False
    cookie_secure: bool = False
    environment: str = "development"
    public_base_url: str = "http://localhost:8080"
    cors_origins: str = (
        "http://localhost:8080,http://127.0.0.1:8080,"
        "http://localhost:8000,http://127.0.0.1:8000"
    )
    media_root: str = "/data/media"
    session_ttl_hours: int = 24 * 7

    cookie_name: str = "session"
    csrf_cookie_name: str = "csrf"

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_host.strip())

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip().rstrip("/") for item in self.cors_origins.split(",") if item.strip()]

    @property
    def docs_enabled(self) -> bool:
        return self.environment != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
