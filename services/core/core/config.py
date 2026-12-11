from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://procure:procure@localhost:5432/procure"
    auth_jwt_secret: str = ""
    ollama_host: str = "https://ollama.com"
    ollama_api_key: str = ""
    llm_model_fast: str = ""
    llm_model_strong: str = ""
    embed_model: str = ""
    classify_threshold: float = 0.7
    classify_batch: int = 25
    supplier_merge_threshold: float = 0.92
    supplier_grey_low: float = 0.78  # calibrated for embeddinggemma
    llm_timeout_s: float = 60.0
    llm_min_interval_s: float = 0.0
    storage_root: str = "./.data/files"
    base_currency: str = "USD"
    max_upload_bytes: int = 50 * 1024 * 1024
    heartbeat_interval_s: int = 15
    heartbeat_max_age_s: int = 60


@lru_cache
def get_settings() -> Settings:
    return Settings()
