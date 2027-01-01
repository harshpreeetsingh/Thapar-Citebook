from __future__ import annotations

import hashlib
import logging
from functools import lru_cache

import numpy as np

from citebook.config import Settings, get_settings
from citebook.textutil import tokenize

log = logging.getLogger(__name__)


class HashEmbedder:
    """Deterministic bag-of-hashed-tokens embedder. No model download."""

    def __init__(self, dim: int = 384):
        self.dim = dim

    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dim), dtype=np.float32)
        for i, text in enumerate(texts):
            vec = out[i]
            for tok in tokenize(text):
                digest = hashlib.md5(tok.encode("utf-8")).digest()
                idx = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] % 2 == 0 else -1.0
                vec[idx] += sign
            norm = float(np.linalg.norm(vec))
            if norm > 0:
                vec /= norm
        return out


class MiniLMEmbedder:
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer

        log.info("loading embedding model %s", model_name)
        self.model = SentenceTransformer(model_name)

    def encode(self, texts: list[str]) -> np.ndarray:
        vectors = self.model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)


@lru_cache
def get_embedder(backend: str | None = None, model: str | None = None, dim: int | None = None):
    settings = get_settings()
    backend = backend or settings.embedding_backend
    dim = dim or settings.embedding_dim
    if backend == "hash":
        return HashEmbedder(dim=dim)
    return MiniLMEmbedder(model or settings.embedding_model)


def embed_texts(texts: list[str], settings: Settings | None = None) -> np.ndarray:
    settings = settings or get_settings()
    if not texts:
        return np.zeros((0, settings.embedding_dim), dtype=np.float32)
    embedder = get_embedder(settings.embedding_backend, settings.embedding_model, settings.embedding_dim)
    return embedder.encode(texts)
