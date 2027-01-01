from __future__ import annotations

import re

from citebook.ingest.loaders import Page
from citebook.textutil import normalize_ws

HEADER_FOOTER_RE = re.compile(
    r"^(page\s+\d+(\s+of\s+\d+)?|"
    r"thapar (institute|university).{0,40}|"
    r"copyright\s*©.*)$",
    re.I,
)


def clean_page_text(text: str) -> str:
    lines = []
    for raw in (text or "").splitlines():
        line = normalize_ws(raw)
        if not line:
            continue
        if HEADER_FOOTER_RE.match(line) and len(line) < 80:
            continue
        lines.append(line)
    return "\n".join(lines)


def clean_pages(pages: list[Page]) -> list[Page]:
    return [Page(number=p.number, text=clean_page_text(p.text)) for p in pages]
