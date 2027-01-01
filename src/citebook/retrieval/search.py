from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from citebook.config import Settings, get_settings
from citebook.db import get_conn
from citebook.embeddings import embed_texts
from citebook.retrieval.rerank import rerank
from citebook.retrieval.rrf import reciprocal_rank_fusion
from citebook.textutil import days_old, lexical_overlap, parse_date, query_coverage


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    title: str
    source_url: str
    section: str
    page_start: int
    page_end: int
    text: str
    published: date | None
    status: str
    dense_score: float = 0.0
    sparse_score: float = 0.0
    rrf_score: float = 0.0
    rerank_score: float | None = None
    stale: bool = False
    extras: dict = field(default_factory=dict)

    def citation(self) -> dict:
        page = (
            str(self.page_start)
            if self.page_start == self.page_end
            else f"{self.page_start}-{self.page_end}"
        )
        return {
            "document_id": self.document_id,
            "title": self.title,
            "section": self.section,
            "page": page,
            "url": self.source_url,
            "published": self.published.isoformat() if self.published else None,
            "status": self.status,
            "stale": self.stale,
        }


def _row_to_chunk(row: dict, settings: Settings) -> RetrievedChunk:
    published = parse_date(row.get("published"))
    age = days_old(published)
    stale = bool(age is not None and age > settings.stale_after_days) or row.get("status") == "superseded"
    return RetrievedChunk(
        chunk_id=row["id"],
        document_id=row["document_id"],
        title=row["title"],
        source_url=row["source_url"],
        section=row.get("section") or "",
        page_start=row.get("page_start") or 1,
        page_end=row.get("page_end") or 1,
        text=row["text"],
        published=published,
        status=row.get("status") or "current",
        dense_score=float(row.get("dense_score") or 0.0),
        sparse_score=float(row.get("sparse_score") or 0.0),
        stale=stale,
    )


def _dense_search(conn, query_vec, k: int) -> list[dict]:
    rows = conn.execute(
        """
        SELECT c.id, c.document_id, c.section, c.page_start, c.page_end, c.text,
               d.title, d.source_url, d.published, d.status,
               1 - (c.embedding <=> %s::vector) AS dense_score
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        ORDER BY c.embedding <=> %s::vector
        LIMIT %s
        """,
        (query_vec, query_vec, k),
    ).fetchall()
    return list(rows)


def _sparse_search(conn, query: str, k: int) -> list[dict]:
    rows = conn.execute(
        """
        SELECT c.id, c.document_id, c.section, c.page_start, c.page_end, c.text,
               d.title, d.source_url, d.published, d.status,
               ts_rank_cd(c.tsv, plainto_tsquery('english', %s)) AS sparse_score
        FROM chunks c
        JOIN documents d ON d.id = c.document_id
        WHERE c.tsv @@ plainto_tsquery('english', %s)
        ORDER BY sparse_score DESC
        LIMIT %s
        """,
        (query, query, k),
    ).fetchall()
    return list(rows)


def retrieve(
    question: str,
    settings: Settings | None = None,
    mode: str | None = None,
) -> list[RetrievedChunk]:
    settings = settings or get_settings()
    mode = mode or settings.retrieval_mode
    query_vec = embed_texts([question], settings)[0].tolist()

    with get_conn(settings) as conn:
        dense_rows = _dense_search(conn, query_vec, settings.dense_k)
        sparse_rows = []
        if mode in {"hybrid", "hybrid_rerank"}:
            sparse_rows = _sparse_search(conn, question, settings.sparse_k)

        by_id: dict[str, dict] = {}
        for row in dense_rows + sparse_rows:
            current = by_id.get(row["id"], dict(row))
            current.update({k: v for k, v in row.items() if v is not None})
            by_id[row["id"]] = current

        if mode == "dense":
            ordered_ids = [r["id"] for r in dense_rows]
            fused = [(i, 0.0) for i in ordered_ids]
        else:
            fused = reciprocal_rank_fusion(
                [
                    [r["id"] for r in dense_rows],
                    [r["id"] for r in sparse_rows],
                ],
                k=settings.rrf_k,
            )

        candidates = []
        for chunk_id, rrf_score in fused:
            row = by_id[chunk_id]
            # Prefer current documents slightly so superseded copies do not dominate.
            if (row.get("status") or "current") == "current":
                rrf_score *= 1.08
            row["rrf_score"] = rrf_score
            candidates.append(row)
        candidates.sort(key=lambda r: r.get("rrf_score") or 0.0, reverse=True)

        if mode == "hybrid_rerank":
            candidates = rerank(question, candidates[: max(settings.final_k * 3, 12)], settings)

        selected = candidates[: settings.final_k]
        chunks = []
        for row in selected:
            chunk = _row_to_chunk(row, settings)
            chunk.rrf_score = float(row.get("rrf_score") or 0.0)
            if "rerank_score" in row:
                chunk.rerank_score = float(row["rerank_score"])
            chunks.append(chunk)
        return chunks


def evidence_is_weak(question: str, chunks: list[RetrievedChunk], settings: Settings) -> bool:
    if not chunks:
        return True
    best_dense = max(c.dense_score for c in chunks)
    best_overlap = max(lexical_overlap(question, c.text) for c in chunks)
    coverage = query_coverage(question, [c.text for c in chunks])
    evidence = " ".join(c.text.lower() for c in chunks)
    q = question.lower()

    # Secrets and unpublished figures should not be guessed from nearby policy text.
    if "password" in q and "password" not in evidence:
        return True
    if "tuition" in q and "fee" in q:
        tuition_chunks = [c.text.lower() for c in chunks if "tuition" in c.text.lower()]
        if not any(("rs" in text or "₹" in text) for text in tuition_chunks):
            return True
        # A programme-specific fee question needs that programme named next to tuition text.
        # Scholarship clauses mention "Tuition Fee" without publishing the actual amount.
        programme_terms = (
            "computer science",
            "computer engineering",
            "mechanical",
            "civil engineering",
            "electrical",
            "electronics",
            "biotechnology",
            "chemical",
            "mechatronics",
        )
        named = [term for term in programme_terms if term in q]
        if named:
            tuition_blob = " ".join(tuition_chunks)
            if not any(term in tuition_blob for term in named):
                return True
    if "one-student-one-job" in q or "only one placement" in q or "one placement offer" in q:
        if "one-student-one-job" not in evidence and "one placement" not in evidence:
            return True

    # Strong semantic match can rescue paraphrases whose wording is absent from the source.
    if best_dense >= 0.45 and best_overlap >= 0.40:
        return False
    if coverage < 0.40:
        return True
    if settings.embedding_backend == "hash":
        return best_overlap < settings.min_lexical_overlap and best_dense < 0.15
    return best_dense < settings.min_dense_score and best_overlap < settings.min_lexical_overlap
