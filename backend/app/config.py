from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # OpenAI
    openai_api_key: str
    openai_model: str = "gpt-4o"
    openai_embedding_model: str = "text-embedding-3-small"

    # RAG tuning
    chunk_size: int = 800
    chunk_overlap: int = 150
    top_k_results: int = 5
    max_response_tokens: int = 2048
    temperature: float = 0.1

    # Storage paths
    upload_dir: Path = Path("uploads")
    faiss_index_dir: Path = Path("faiss_index")

    # CORS
    cors_origins: List[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Session TTL in seconds (in-memory; swap for Redis in prod)
    session_ttl: int = 3600


@lru_cache()
def get_settings() -> Settings:
    return Settings()
