from datetime import date

from citebook.config import Settings
from citebook.retrieval.search import RetrievedChunk, evidence_is_weak


def _chunk(text: str, dense: float = 0.6) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="c1",
        document_id="academic-regulations-2026",
        title="Academic Regulations",
        source_url="https://example.test",
        section="Scholarships",
        page_start=29,
        page_end=30,
        text=text,
        published=date(2026, 3, 1),
        status="current",
        dense_score=dense,
    )


def test_tuition_question_refuses_scholarship_text():
    settings = Settings(embedding_backend="minilm")
    chunks = [
        _chunk(
            "MERIT SCHOLARSHIPS-I Tuition Fee + Development Fee waive off "
            "Shall be published in the prospectus. Rs. 15,000 prize."
        )
    ]
    question = "What is the exact 2026-27 tuition fee for BTech Computer Science?"
    assert evidence_is_weak(question, chunks, settings)


def test_password_question_refuses_when_password_absent():
    settings = Settings(embedding_backend="minilm")
    chunks = [_chunk("Hostel In-Time: 8:30 PM", dense=0.5)]
    assert evidence_is_weak("What is the WiFi password for Hostel H?", chunks, settings)
