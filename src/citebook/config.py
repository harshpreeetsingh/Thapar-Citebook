from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://citebook:citebook@localhost:5432/citebook"
    corpus_config: Path = ROOT / "config" / "corpus.thapar.yaml"
    data_dir: Path = ROOT / "data" / "raw"

    embedding_backend: Literal["minilm", "hash"] = "minilm"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384

    retrieval_mode: Literal["dense", "hybrid", "hybrid_rerank"] = "hybrid"
    chunk_size: int = 180
    chunk_overlap: int = 40
    dense_k: int = 20
    sparse_k: int = 20
    rrf_k: int = 60
    final_k: int = 6
    reranker_enabled: bool = True
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    min_dense_score: float = 0.28
    min_lexical_overlap: float = 0.08

    llm_backend: Literal["mock", "ollama", "openai"] = "mock"
    llm_base_url: str = "http://localhost:11434/v1"
    llm_api_key: str = "ollama"
    llm_model: str = "qwen2.5:0.5b"
    llm_timeout_s: float = 60.0

    max_question_chars: int = 800
    rate_limit_per_minute: int = 30
    stale_after_days: int = 1095
    log_level: str = "INFO"

    app_name: str = "Citebook"
    refusal_text: str = "not found in the official documents"


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings() -> None:
    get_settings.cache_clear()
