from __future__ import annotations

import time
from collections import defaultdict, deque

from citebook.config import Settings, get_settings
from citebook.textutil import looks_like_injection, strip_injection


class RateLimiter:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.time()
        window = self.hits[key]
        while window and now - window[0] > 60:
            window.popleft()
        if len(window) >= self.per_minute:
            return False
        window.append(now)
        return True


_limiter: RateLimiter | None = None


def get_limiter(settings: Settings | None = None) -> RateLimiter:
    global _limiter
    settings = settings or get_settings()
    if _limiter is None or _limiter.per_minute != settings.rate_limit_per_minute:
        _limiter = RateLimiter(settings.rate_limit_per_minute)
    return _limiter


def validate_question(question: str, settings: Settings | None = None) -> str:
    settings = settings or get_settings()
    q = (question or "").strip()
    if not q:
        raise ValueError("question is empty")
    if len(q) > settings.max_question_chars:
        raise ValueError(f"question exceeds {settings.max_question_chars} characters")
    if looks_like_injection(q) and len(q) > 240:
        # Long injection-style prompts are rejected; short mixed questions still go through
        # because the system prompt already tells the model to ignore them.
        raise ValueError("question looks like a prompt-injection attempt")
    return strip_injection(q)
