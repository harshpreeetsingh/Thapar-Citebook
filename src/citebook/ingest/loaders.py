from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader

from citebook.textutil import normalize_ws


@dataclass
class Page:
    number: int
    text: str


def load_pdf(path: Path) -> list[Page]:
    reader = PdfReader(str(path))
    pages: list[Page] = []
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append(Page(number=i, text=text))
    return pages


def load_html(path: Path) -> list[Page]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(raw, "lxml")
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header"]):
        tag.decompose()
    main = soup.find("main") or soup.find(id="main") or soup.body or soup
    text = main.get_text("\n", strip=True)
    return [Page(number=1, text=text)]


def load_source(path: Path, kind: str) -> list[Page]:
    if kind == "pdf":
        return load_pdf(path)
    if kind == "html":
        return load_html(path)
    raise ValueError(f"unsupported kind: {kind}")


def pages_to_text(pages: list[Page]) -> str:
    return "\n\n".join(normalize_ws(p.text) for p in pages if p.text.strip())
