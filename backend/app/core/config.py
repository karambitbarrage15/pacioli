from functools import lru_cache
from decimal import Decimal
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Clearline"
    app_env: str = "development"
    demo_mode: bool = True
    log_level: str = "INFO"

    database_url: str = "sqlite:///./clearline.db"

    jwt_secret: str = "dev-clearline-secret-change-in-production-min-32-chars"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    broker_backend: str = "inprocess"  # inprocess | celery | kafka
    redis_url: str = "redis://localhost:6379/0"
    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_trade_topic: str = "clearline.trades.ingest"

    recon_price_tolerance_bps: Decimal = Decimal("1.0")
    recon_abs_price_tolerance: Decimal = Decimal("0.01")

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
