from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://procure:procure@localhost:5432/procure"
    auth_jwt_secret: str = ""
    heartbeat_interval_s: int = 15
    heartbeat_max_age_s: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
