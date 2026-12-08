import os
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite+pysqlite:///./data/copilot.db"
    chroma_path: str = "./data/chroma"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"
    llama_base_url: str = "http://localhost:11434/v1"
    llama_model: str = "llama3.3"
    llama_api_key: str = "ollama"
    routing_mode: str = "auto"
    embedding_backend: str = "local"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @field_validator("routing_mode")
    @classmethod
    def check_routing_mode(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"auto", "openai", "llama"}:
            raise ValueError("ROUTING_MODE must be auto, openai, or llama")
        return cleaned

    @field_validator("embedding_backend")
    @classmethod
    def check_embedding_backend(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"local", "openai", "hash"}:
            raise ValueError("EMBEDDING_BACKEND must be local, openai, or hash")
        return cleaned


@lru_cache
def get_settings() -> Settings:
    return Settings()
