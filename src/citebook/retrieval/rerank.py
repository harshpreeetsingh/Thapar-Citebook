from __future__ import annotations

import logging
from functools import lru_cache

from citebook.config import Settings, get_settings
from citebook.textutil import lexical_overlap

log = logging.getLogger(__name__)


@lru_cache
def _cross_encoder(model_name: str):
    from sentence_transformers import CrossEncoder

    log.info("loading reranker %s", model_name)
    return CrossEncoder(model_name)


def rerank(
    query: str,
    passages: list[dict],
    settings: Settings | None = None,
) -> list[dict]:
    settings = settings or get_settings()
    if not passages:
        return []
    if not settings.reranker_enabled or settings.embedding_backend == "hash":
        scored = []
        for p in passages:
            item = dict(p)
            item["rerank_score"] = lexical_overlap(query, p["text"])
            scored.append(item)
        scored.sort(key=lambda x: x["rerank_score"], reverse=True)
        return scored

    model = _cross_encoder(settings.reranker_model)
    pairs = [(query, p["text"]) for p in passages]
    scores = model.predict(pairs)
    scored = []
    for p, score in zip(passages, scores):
        item = dict(p)
        item["rerank_score"] = float(score)
        scored.append(item)
    scored.sort(key=lambda x: x["rerank_score"], reverse=True)
    return scored
