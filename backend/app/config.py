from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache
from typing import List


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # ─── App ──────────────────────────────────────────────────────────────
    app_name: str = "RestaurantOS"
    app_version: str = "1.0.0"
    environment: str = "development"

    # ─── Database ─────────────────────────────────────────────────────────
    database_url: str
    database_url_sync: str = ""  # Auto-derived if not set

    # ─── Redis ────────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"

    # ─── Security ─────────────────────────────────────────────────────────
    secret_key: str
    # Fernet key for AES-256 symmetric encryption of tenant secrets
    encryption_key: str
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30

    # ─── CORS ─────────────────────────────────────────────────────────────
    allowed_origins: str = "http://localhost:3000"

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",")]

    # ─── WhatsApp ─────────────────────────────────────────────────────────
    whatsapp_verify_token: str = "restaurantos_webhook_verify"

    # ─── Email ────────────────────────────────────────────────────────────
    default_imap_server: str = "imap.gmail.com"
    default_imap_port: int = 993

    # ─── Rate Limiting ────────────────────────────────────────────────────
    rate_limit_per_minute: int = 60

    def model_post_init(self, __context):
        # Auto-derive sync URL from async URL for Alembic
        if not self.database_url_sync:
            object.__setattr__(
                self,
                "database_url_sync",
                self.database_url.replace("postgresql+asyncpg://", "postgresql://"),
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
