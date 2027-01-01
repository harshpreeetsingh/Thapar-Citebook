from datetime import date

from citebook.answer import answer_needs_extractive_fallback, ensure_inline_citation
from citebook.retrieval.search import RetrievedChunk


def _chunk() -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="c1",
        document_id="hostel-timings",
        title="Hostel Timings",
        source_url="https://example.test",
        section="Introduction",
        page_start=1,
        page_end=1,
        text="Hostel In-Time: 8:30 PM",
        published=date(2026, 1, 1),
        status="current",
    )


def test_ensure_inline_citation_appends_when_missing():
    text = ensure_inline_citation("8:30 PM", [_chunk()], "not found in the official documents")
    assert "Hostel Timings" in text
    assert "8:30 PM" in text


def test_ensure_inline_citation_leaves_refusal_alone():
    refusal = "not found in the official documents"
    assert ensure_inline_citation(refusal, [_chunk()], refusal) == refusal


def test_percent_not_in_evidence_triggers_fallback():
    refusal = "not found in the official documents"
    chunk = _chunk()
    chunk.text = "A student must have attended not less than 75% of total classes."
    assert answer_needs_extractive_fallback("10% [Hostel Timings | Introduction | page 1]", [chunk], refusal)
    assert not answer_needs_extractive_fallback(
        "75% [Hostel Timings | Introduction | page 1]", [chunk], refusal
    )
