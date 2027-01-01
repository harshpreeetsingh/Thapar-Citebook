from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from citebook.config import Settings, get_settings
from citebook.textutil import parse_date


@dataclass
class Source:
    id: str
    title: str
    kind: str
    path: str
    url: str
    published: date | None
    status: str
    topics: list[str]


@dataclass
class Corpus:
    university: str
    short_name: str
    homepage: str
    retrieved_on: date | None
    sources: list[Source]


def load_corpus(path: Path | None = None, settings: Settings | None = None) -> Corpus:
    settings = settings or get_settings()
    path = Path(path or settings.corpus_config)
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    sources = []
    for item in raw.get("sources", []):
        sources.append(
            Source(
                id=item["id"],
                title=item["title"],
                kind=item["kind"],
                path=item["path"],
                url=item["url"],
                published=parse_date(item.get("published")),
                status=item.get("status", "current"),
                topics=list(item.get("topics") or []),
            )
        )
    return Corpus(
        university=raw.get("university", ""),
        short_name=raw.get("short_name", ""),
        homepage=raw.get("homepage", ""),
        retrieved_on=parse_date(raw.get("retrieved_on")),
        sources=sources,
    )
