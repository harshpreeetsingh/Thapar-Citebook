from __future__ import annotations

from citebook.textutil import lexical_overlap, normalize_ws, tokenize


def passage_hit(chunk_text: str, gold_passage: str, min_overlap: float = 0.45) -> bool:
    gold = normalize_ws(gold_passage).lower()
    chunk = normalize_ws(chunk_text).lower()
    if not gold or not chunk:
        return False
    if gold[:80] in chunk or chunk[:80] in gold:
        return True
    gold_toks = set(tokenize(gold_passage))
    chunk_toks = set(tokenize(chunk_text))
    if not gold_toks:
        return False
    return len(gold_toks & chunk_toks) / len(gold_toks) >= min_overlap


def retrieval_hit(chunks: list[dict], gold_sources: list[dict]) -> tuple[bool, int | None]:
    """Return (hit, rank) where rank is 1-based index of first matching chunk."""
    if not gold_sources:
        return False, None
    for rank, chunk in enumerate(chunks, start=1):
        for gold in gold_sources:
            same_doc = chunk.get("document_id") == gold.get("doc_id")
            passage_ok = passage_hit(chunk.get("text") or "", gold.get("passage") or "")
            page_ok = False
            if gold.get("page") and chunk.get("page_start"):
                page = int(gold["page"])
                page_ok = chunk["page_start"] <= page <= (chunk.get("page_end") or chunk["page_start"])
            if same_doc and (passage_ok or page_ok):
                return True, rank
    return False, None


def mrr_from_rank(rank: int | None) -> float:
    return 0.0 if not rank else 1.0 / rank


def citation_accuracy(
    citations: list[dict],
    gold_sources: list[dict],
    refused: bool,
    answerable: bool,
    answer: str = "",
) -> float:
    if not answerable:
        return 1.0 if refused else 0.0
    if refused or not citations or not gold_sources:
        return 0.0
    gold_docs = {g["doc_id"] for g in gold_sources}
    # Prefer the document actually named in the answer. Returning every retrieved
    # chunk as a citation would otherwise inflate the score.
    named = [
        c
        for c in citations
        if (c.get("title") and c["title"] in (answer or ""))
        or (c.get("document_id") and c["document_id"] in (answer or ""))
    ]
    if named:
        return 1.0 if any(c.get("document_id") in gold_docs for c in named) else 0.0
    return 0.0


def lexical_faithfulness(answer: str, chunks: list[dict]) -> float:
    if not answer or not chunks:
        return 0.0
    context = " ".join(c.get("text") or "" for c in chunks)
    return lexical_overlap(answer, context)


def refusal_correct(refused: bool, answerable: bool) -> bool:
    if answerable:
        return not refused
    return refused
