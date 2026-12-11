"""All settings in one place. Values come from environment variables or backend/.env."""
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    # Gemini (SecretStr stops the key from being printed by accident)
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_api_version: str = "v1beta"  # stated here because the SDK's default changed in 3.0
    gemini_timeout_seconds: int = Field(120, ge=10, le=600)
    gemini_max_retries: int = Field(3, ge=0, le=6)

    # Embeddings
    embedding_provider: Literal["sentence-transformers", "gemini", "hashing"] = "sentence-transformers"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_query_prefix: str = "Represent this sentence for searching relevant passages: "

    # Storage. Defaults need no extra software: SQLite file + embedded Qdrant folder.
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'outputs' / 'app.db').as_posix()}"
    qdrant_url: str = ""
    qdrant_path: Path = BACKEND_DIR / "outputs" / "qdrant"
    upload_dir: Path = BACKEND_DIR / "uploads"
    output_dir: Path = BACKEND_DIR / "outputs"

    # Document processing
    max_upload_mb: int = Field(25, ge=1, le=200)
    max_pages: int = Field(200, ge=1, le=2000)
    chunk_words: int = Field(220, ge=50, le=1000)
    chunk_overlap_words: int = Field(40, ge=0, le=200)
    ocr_enabled: bool = False
    ocr_language: str = "eng"

    # Retrieval and analysis
    top_k: int = Field(8, ge=1, le=30)
    min_score: float = 0.25
    max_context_chars: int = Field(60_000, ge=5_000, le=400_000)

    # Security
    allow_registration: bool = True
    session_hours: int = Field(24 * 7, ge=1)
    frontend_origin: str = "http://localhost:5173"
    allowed_hosts: str = "localhost,127.0.0.1"
    auth_rate_per_minute: int = 10
    ai_rate_per_minute: int = 10
    upload_rate_per_minute: int = 20
    enable_api_docs: bool = True

    @model_validator(mode="after")
    def _check_overlap(self):
        if self.chunk_overlap_words >= self.chunk_words:
            raise ValueError("CHUNK_OVERLAP_WORDS must be smaller than CHUNK_WORDS")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
