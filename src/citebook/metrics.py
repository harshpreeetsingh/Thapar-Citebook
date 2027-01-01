from __future__ import annotations

from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

ASK_LATENCY = Histogram(
    "citebook_ask_latency_seconds",
    "End-to-end /ask latency",
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 20, 40),
)
ASK_REQUESTS = Counter("citebook_ask_requests_total", "Ask requests", ["refused"])
RETRIEVAL_HITS = Counter("citebook_retrieval_hits_total", "Answers with non-weak evidence")
RETRIEVAL_MISSES = Counter("citebook_retrieval_misses_total", "Answers refused for weak evidence")
TOKENS = Counter("citebook_tokens_total", "LLM tokens", ["kind"])
INDEXED_CHUNKS = Gauge("citebook_indexed_chunks", "Chunks currently indexed")
RATE_LIMITED = Counter("citebook_rate_limited_total", "Requests rejected by rate limit")


def metrics_payload() -> tuple[bytes, str]:
    return generate_latest(), CONTENT_TYPE_LATEST
