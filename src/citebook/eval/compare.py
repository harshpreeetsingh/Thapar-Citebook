from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from citebook.config import ROOT, get_settings, reset_settings
from citebook.eval.run import run_eval
from citebook.ingest.pipeline import ingest_corpus


CONFIGS = [
    {"name": "dense_c180", "mode": "dense", "chunk_size": 180},
    {"name": "hybrid_c180", "mode": "hybrid", "chunk_size": 180},
    {"name": "hybrid_rerank_c180", "mode": "hybrid_rerank", "chunk_size": 180},
    {"name": "hybrid_rerank_c320", "mode": "hybrid_rerank", "chunk_size": 320},
    {"name": "dense_c320", "mode": "dense", "chunk_size": 320},
    {"name": "hybrid_c320", "mode": "hybrid", "chunk_size": 320},
]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", default=str(ROOT / "data" / "eval" / "questions.jsonl"))
    parser.add_argument("--out", default=str(ROOT / "data" / "eval" / "runs" / "compare.json"))
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()

    results = []
    last_chunk = None
    for cfg in CONFIGS:
        os.environ["RETRIEVAL_MODE"] = cfg["mode"]
        os.environ["CHUNK_SIZE"] = str(cfg["chunk_size"])
        reset_settings()
        settings = get_settings()
        settings.retrieval_mode = cfg["mode"]  # type: ignore[misc]
        settings.chunk_size = cfg["chunk_size"]
        if last_chunk != cfg["chunk_size"]:
            ingest_corpus(settings=settings, force=True)
            last_chunk = cfg["chunk_size"]
        result = run_eval(
            Path(args.questions),
            settings=settings,
            reindex=False,
            generate=args.generate,
        )
        results.append({"config": cfg, "summary": result["summary"]})
        print(cfg["name"], result["summary"])

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
