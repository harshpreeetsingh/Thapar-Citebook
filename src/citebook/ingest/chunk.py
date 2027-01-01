from __future__ import annotations

import re
from dataclasses import dataclass

from citebook.ingest.loaders import Page
from citebook.textutil import tokenize

SECTION_RE = re.compile(
    r"^(?:"
    r"SCHEDULE\s+[A-Z0-9\-]+|"
    r"PART\s*[-–]?\s*[A-Z]|"
    r"\d+(?:\.\d+){0,3}\s+[A-Z][A-Z0-9 /,&()'’\-]{3,}|"
    r"[A-Z][A-Z0-9 /,&()'’\-]{8,}"
    r")$"
)


@dataclass
class Chunk:
    chunk_index: int
    section: str
    page_start: int
    page_end: int
    text: str


def detect_section(line: str, current: str) -> str:
    candidate = line.strip()
    if 4 <= len(candidate) <= 90 and SECTION_RE.match(candidate):
        return candidate[:90]
    return current


def chunk_pages(
    pages: list[Page],
    chunk_size: int = 180,
    overlap: int = 40,
) -> list[Chunk]:
    """Word-based chunks that keep page and section metadata."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    overlap = max(0, min(overlap, chunk_size - 1))

    units: list[tuple[str, int, str]] = []
    section = "Introduction"
    for page in pages:
        for line in page.text.splitlines():
            section = detect_section(line, section)
            words = line.split()
            for word in words:
                units.append((word, page.number, section))

    if not units:
        return []

    chunks: list[Chunk] = []
    start = 0
    index = 0
    step = max(1, chunk_size - overlap)
    while start < len(units):
        window = units[start : start + chunk_size]
        words = [w for w, _, _ in window]
        pages_in = [p for _, p, _ in window]
        sections = [s for _, _, s in window]
        text = " ".join(words)
        chunks.append(
            Chunk(
                chunk_index=index,
                section=sections[len(sections) // 2],
                page_start=min(pages_in),
                page_end=max(pages_in),
                text=text,
            )
        )
        index += 1
        if start + chunk_size >= len(units):
            break
        start += step
    return chunks


def chunk_token_count(text: str) -> int:
    return len(tokenize(text))
