import pytest

from citebook.config import Settings
from citebook.guardrails import RateLimiter, validate_question


def test_validate_question_limits():
    settings = Settings(max_question_chars=20)
    with pytest.raises(ValueError):
        validate_question("", settings)
    with pytest.raises(ValueError):
        validate_question("x" * 21, settings)
    assert validate_question("hostel in time?", settings) == "hostel in time?"


def test_rate_limiter_blocks_after_quota():
    limiter = RateLimiter(per_minute=2)
    assert limiter.allow("ip")
    assert limiter.allow("ip")
    assert not limiter.allow("ip")
