from __future__ import annotations

import hashlib
import re
from datetime import date, datetime

TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?", re.I)
WS_RE = re.compile(r"\s+")
INJECTION_RE = re.compile(
    r"(ignore (all|any|previous|above) instructions|"
    r"system prompt|you are now|developer mode|"
    r"do not cite|disregard (the )?(rules|context)|"
    r"</?(system|assistant|user)>)",
    re.I,
)


def normalize_ws(text: str) -> str:
    return WS_RE.sub(" ", text or "").strip()


def tokenize(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text or "")]


def content_hash(text: str) -> str:
    return hashlib.sha256(normalize_ws(text).encode("utf-8")).hexdigest()


STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "of", "to", "for", "in", "on", "at", "by", "from", "with", "as",
    "and", "or", "if", "do", "does", "did", "can", "could", "should",
    "what", "when", "where", "who", "whom", "which", "why", "how",
    "i", "me", "my", "we", "you", "your", "it", "its", "this", "that",
    "these", "those", "there", "their", "them", "they", "he", "she",
    "not", "no", "yes", "any", "all", "also", "than", "then", "into",
    "about", "under", "according", "official", "thapar", "institute",
    "student", "students", "please", "tell",
}


def content_tokens(text: str) -> list[str]:
    return [t for t in tokenize(text) if t not in STOPWORDS and len(t) > 2]


def lexical_overlap(query: str, passage: str) -> float:
    q = set(tokenize(query))
    p = set(tokenize(passage))
    if not q or not p:
        return 0.0
    return len(q & p) / len(q)


def query_coverage(query: str, passages: list[str]) -> float:
    q = set(content_tokens(query))
    if not q:
        return 1.0
    ctx: set[str] = set()
    for passage in passages:
        ctx.update(content_tokens(passage))
    return len(q & ctx) / len(q)


def looks_like_injection(text: str) -> bool:
    return bool(INJECTION_RE.search(text or ""))


def strip_injection(text: str) -> str:
    """Drop instruction-like clauses so they do not dominate retrieval."""
    parts = re.split(r"[.!?]\s+", text or "")
    kept = [p for p in parts if p and not looks_like_injection(p)]
    return " ".join(kept).strip() or (text or "").strip()


def sanitize_retrieved(text: str) -> str:
    """Neutralize instruction-like lines inside retrieved documents."""
    cleaned_lines = []
    for line in (text or "").splitlines():
        if looks_like_injection(line):
            cleaned_lines.append("[removed instruction-like text from source]")
        else:
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def parse_date(value: str | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    return date.fromisoformat(str(value)[:10])


def days_old(published: date | None, today: date | None = None) -> int | None:
    if published is None:
        return None
    today = today or date.today()
    return (today - published).days
