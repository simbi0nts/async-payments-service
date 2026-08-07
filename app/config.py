from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    DATABASE_URL: str
    RABBITMQ_URL: str
    API_KEY: str
    OUTBOX_POLL_INTERVAL: int = 1


settings = Settings()
