from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "payment-processor"
    log_level: str = "INFO"

    api_key: str = Field(min_length=1)

    database_url: str = Field(min_length=1)
    rabbitmq_url: str = Field(min_length=1)

    payments_new_queue: str = "payments.new"
    payments_dlq_queue: str = "payments.dlq"

    outbox_poll_interval_seconds: float = 1.0
    outbox_batch_size: int = 50
    outbox_max_attempts: int = 3

    consumer_max_attempts: int = 3
    webhook_max_attempts: int = 3
    webhook_timeout_seconds: float = 5.0


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()