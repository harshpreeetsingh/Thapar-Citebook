from __future__ import annotations

import re
import time
from collections.abc import Iterator
from typing import Any

from citebook.config import Settings, get_settings
from citebook.db import get_conn
from citebook.guardrails import validate_question
from citebook.llm import MockLLM, get_llm
from citebook.metrics import ASK_LATENCY, ASK_REQUESTS, RETRIEVAL_HITS, RETRIEVAL_MISSES, TOKENS
from citebook.retrieval.search import RetrievedChunk, evidence_is_weak, retrieve
from citebook.textutil import content_tokens, lexical_overlap, looks_like_injection

PERCENT_RE = re.compile(r"\d+(?:\.\d+)?%")
CITATION_RE = re.compile(r"\[[^\]]+\]")


def _answer_body(text: str) -> str:
    return CITATION_RE.sub(" ", text or "").strip()


def answer_needs_extractive_fallback(text: str, chunks: list[RetrievedChunk], refusal: str) -> bool:
    """Catch tiny-model answers that ignore the retrieved clauses."""
    if not text or refusal.lower() in text.lower() or not chunks:
        return False
    body = _answer_body(text)
    evidence = " ".join(chunk.text for chunk in chunks)
    for pct in PERCENT_RE.findall(body):
        if pct not in evidence:
            return True
    tokens = content_tokens(body)
    if len(tokens) < 2 and not re.search(r"\d", body):
        return True
    if tokens and lexical_overlap(body, evidence) < 0.34:
        return True
    return False


def maybe_extractive_fallback(
    question: str,
    text: str,
    chunks: list[RetrievedChunk],
    refusal: str,
) -> str:
    if not answer_needs_extractive_fallback(text, chunks, refusal):
        return text
    return MockLLM().complete(question, chunks, refusal)["text"]


def ensure_inline_citation(text: str, chunks: list[RetrievedChunk], refusal: str) -> str:
    """If the model omitted a citation, attach the top current source."""
    if not text or refusal.lower() in text.lower() or not chunks:
        return text
    if any(chunk.title and chunk.title in text for chunk in chunks):
        return text
    chosen = next((chunk for chunk in chunks if chunk.status == "current"), chunks[0])
    cite = chosen.citation()
    return f"{text.rstrip()} [{cite['title']} | {cite['section']} | page {cite['page']}]"


def answer_question(
    question: str,
    settings: Settings | None = None,
    mode: str | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    started = time.perf_counter()
    q = validate_question(question, settings)
    chunks = retrieve(q, settings=settings, mode=mode)
    weak = evidence_is_weak(q, chunks, settings)
    llm = get_llm(settings)

    if weak:
        text = settings.refusal_text
        usage = {"prompt_tokens": 0, "completion_tokens": 0, "model": settings.llm_backend}
        refused = True
        RETRIEVAL_MISSES.inc()
    else:
        result = llm.complete(q, chunks, settings.refusal_text)
        text = (result.get("text") or "").strip() or settings.refusal_text
        usage = result
        refused = settings.refusal_text.lower() in text.lower()
        if not refused:
            text = maybe_extractive_fallback(q, text, chunks, settings.refusal_text)
            refused = settings.refusal_text.lower() in text.lower()
        if not refused:
            text = ensure_inline_citation(text, chunks, settings.refusal_text)
        if refused:
            RETRIEVAL_MISSES.inc()
        else:
            RETRIEVAL_HITS.inc()

    citations = [c.citation() | {"excerpt": c.text[:280]} for c in chunks]
    stale_flags = [c.citation() for c in chunks if c.stale]
    latency_ms = int((time.perf_counter() - started) * 1000)
    ASK_LATENCY.observe(latency_ms / 1000)
    ASK_REQUESTS.labels(refused=str(refused).lower()).inc()
    TOKENS.labels(kind="prompt").inc(int(usage.get("prompt_tokens") or 0))
    TOKENS.labels(kind="completion").inc(int(usage.get("completion_tokens") or 0))

    try:
        with get_conn(settings) as conn:
            conn.execute(
                """
                INSERT INTO ask_logs (
                    question, refused, latency_ms, retrieval_hit,
                    prompt_tokens, completion_tokens, retrieval_mode
                ) VALUES (%s,%s,%s,%s,%s,%s,%s)
                """,
                (
                    q[:500],
                    refused,
                    latency_ms,
                    not weak,
                    int(usage.get("prompt_tokens") or 0),
                    int(usage.get("completion_tokens") or 0),
                    mode or settings.retrieval_mode,
                ),
            )
    except Exception:
        pass

    return {
        "question": q,
        "answer": text,
        "refused": refused,
        "citations": citations,
        "stale_citations": stale_flags,
        "injection_warning": looks_like_injection(q),
        "latency_ms": latency_ms,
        "usage": {
            "prompt_tokens": int(usage.get("prompt_tokens") or 0),
            "completion_tokens": int(usage.get("completion_tokens") or 0),
            "model": usage.get("model") or settings.llm_model,
        },
        "retrieval_mode": mode or settings.retrieval_mode,
    }


def stream_answer(question: str, settings: Settings | None = None) -> Iterator[dict[str, Any]]:
    settings = settings or get_settings()
    q = validate_question(question, settings)
    chunks = retrieve(q, settings=settings)
    citations = [c.citation() | {"excerpt": c.text[:280]} for c in chunks]
    yield {"event": "citations", "citations": citations, "stale_citations": [c for c in citations if c["stale"]]}

    if evidence_is_weak(q, chunks, settings):
        yield {"event": "token", "text": settings.refusal_text}
        yield {"event": "done", "refused": True}
        return

    llm = get_llm(settings)
    collected = []
    for token in llm.stream(q, chunks, settings.refusal_text):
        collected.append(token)
        yield {"event": "token", "text": token}
    text = "".join(collected)
    refused = settings.refusal_text.lower() in text.lower()
    if not refused:
        replaced = maybe_extractive_fallback(q, text, chunks, settings.refusal_text)
        if replaced != text:
            text = replaced
            yield {"event": "replace", "text": text}
        refused = settings.refusal_text.lower() in text.lower()
    if not refused:
        cited = ensure_inline_citation(text, chunks, settings.refusal_text)
        if cited != text:
            extra = cited[len(text) :]
            if extra:
                yield {"event": "token", "text": extra}
            text = cited
    yield {"event": "done", "refused": refused, "answer": text}
