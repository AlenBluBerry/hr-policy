from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "PolicyMind API"
    environment: str = "development"
    api_key: str = ""
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    qdrant_url: str = ""
    qdrant_api_key: str = ""
    qdrant_path: str = "./data/qdrant"
    collection_name: str = "hr_policy"
    documents_dir: str = "./data/documents"
    chunk_size: int = 1800
    chunk_overlap: int = 250
    default_top_k: int = 5
    max_top_k: int = 15
    default_score_threshold: float = 0.35
    max_upload_mb: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache(maxsize=1)
def get_settings():
    return Settings()
