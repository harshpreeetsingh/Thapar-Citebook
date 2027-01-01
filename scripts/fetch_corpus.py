#!/usr/bin/env python3
"""Download corpus files listed in the corpus YAML if they are missing."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default=str(ROOT / "config" / "corpus.thapar.yaml"))
    parser.add_argument("--data-dir", default=str(ROOT / "data" / "raw"))
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    raw = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    data_dir = Path(args.data_dir)
    headers = {"User-Agent": "Citebook/0.1 (public-document research)"}
    with httpx.Client(follow_redirects=True, timeout=60.0, headers=headers) as client:
        for source in raw["sources"]:
            dest = data_dir / source["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists() and not args.force:
                print(f"keep {dest}")
                continue
            print(f"fetch {source['url']} -> {dest}")
            resp = client.get(source["url"])
            resp.raise_for_status()
            dest.write_bytes(resp.content)
    print("done")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(exc, file=sys.stderr)
        raise
