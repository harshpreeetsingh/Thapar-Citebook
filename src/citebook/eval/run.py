from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

from citebook.answer import answer_question
from citebook.config import ROOT, Settings, get_settings, reset_settings
from citebook.eval.metrics import (
    citation_accuracy,
    lexical_faithfulness,
    mrr_from_rank,
    refusal_correct,
    retrieval_hit,
)
from citebook.ingest.pipeline import ingest_corpus
from citebook.llm import get_llm
from citebook.retrieval.search import retrieve


def load_questions(path: Path, subset: str | None = None) -> list[dict]:
    items = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        if subset == "ci" and not item.get("ci_subset"):
            continue
        items.append(item)
    return items


def judge_faithfulness(question: str, answer: str, chunks: list[dict], settings: Settings) -> float:
    lexical = lexical_faithfulness(answer, chunks)
    if settings.llm_backend == "mock":
        return lexical
    llm = get_llm(settings)
    prompt = (
        "Score faithfulness from 0 to 1. 1 means every claim is supported by the sources. "
        "Reply with a single number.\n"
        f"Question: {question}\nAnswer: {answer}\nSources:\n"
        + "\n".join(c.get("text", "")[:400] for c in chunks[:4])
    )
    try:
        result = llm.complete(prompt, [], settings.refusal_text)
        text = result.get("text") or ""
        for tok in text.replace(",", " ").split():
            try:
                val = float(tok)
                if 0.0 <= val <= 1.0:
                    return 0.5 * val + 0.5 * lexical
            except ValueError:
                continue
    except Exception:
        pass
    return lexical


def run_eval(
    questions_path: Path,
    settings: Settings | None = None,
    subset: str | None = None,
    reindex: bool = False,
    generate: bool = True,
) -> dict:
    settings = settings or get_settings()
    if reindex:
        ingest_corpus(settings=settings, force=True)
    questions = load_questions(questions_path, subset=subset)
    rows = []
    latencies = []
    prompt_tokens = 0
    completion_tokens = 0

    for item in questions:
        t0 = time.perf_counter()
        chunks = retrieve(item["question"], settings=settings)
        chunk_dicts = [
            {
                "document_id": c.document_id,
                "page_start": c.page_start,
                "page_end": c.page_end,
                "text": c.text,
                "title": c.title,
            }
            for c in chunks
        ]
        hit, rank = retrieval_hit(chunk_dicts, item.get("gold_sources") or [])
        retrieve_ms = (time.perf_counter() - t0) * 1000

        answer_payload = None
        refused = False
        answer = ""
        citations = []
        faith = 0.0
        cite_acc = 0.0
        gen_ms = 0.0
        if generate:
            g0 = time.perf_counter()
            answer_payload = answer_question(item["question"], settings=settings)
            gen_ms = (time.perf_counter() - g0) * 1000
            refused = bool(answer_payload["refused"])
            answer = answer_payload["answer"]
            citations = answer_payload["citations"]
            faith = judge_faithfulness(item["question"], answer, chunk_dicts, settings)
            cite_acc = citation_accuracy(
                citations,
                item.get("gold_sources") or [],
                refused,
                item["answerable"],
                answer=answer,
            )
            prompt_tokens += answer_payload["usage"]["prompt_tokens"]
            completion_tokens += answer_payload["usage"]["completion_tokens"]
            latencies.append(answer_payload["latency_ms"])
        else:
            latencies.append(retrieve_ms)

        rows.append(
            {
                "id": item["id"],
                "question": item["question"],
                "answerable": item["answerable"],
                "retrieval_hit": hit if item["answerable"] else None,
                "rank": rank,
                "mrr": mrr_from_rank(rank) if item["answerable"] else None,
                "refused": refused,
                "refusal_correct": refusal_correct(refused, item["answerable"]) if generate else None,
                "citation_accuracy": cite_acc if generate else None,
                "faithfulness": faith if generate else None,
                "retrieve_ms": round(retrieve_ms, 1),
                "latency_ms": round(gen_ms or retrieve_ms, 1),
                "answer": answer,
            }
        )

    answerable = [r for r in rows if r["answerable"]]
    unanswerable = [r for r in rows if not r["answerable"]]
    recall = (
        sum(1 for r in answerable if r["retrieval_hit"]) / len(answerable) if answerable else 0.0
    )
    mrr = statistics.mean(r["mrr"] for r in answerable) if answerable else 0.0
    summary = {
        "n": len(rows),
        "n_answerable": len(answerable),
        "n_unanswerable": len(unanswerable),
        "retrieval_mode": settings.retrieval_mode,
        "chunk_size": settings.chunk_size,
        "embedding_backend": settings.embedding_backend,
        "llm_backend": settings.llm_backend,
        "recall_at_k": round(recall, 4),
        "mrr": round(mrr, 4),
        "k": settings.final_k,
        "latency_p50_ms": round(statistics.median(latencies), 1) if latencies else None,
        "latency_p95_ms": round(sorted(latencies)[max(0, int(0.95 * len(latencies)) - 1)], 1)
        if latencies
        else None,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "estimated_cost_usd": 0.0 if settings.llm_backend in {"mock", "ollama"} else None,
    }
    if generate:
        summary["citation_accuracy"] = round(
            statistics.mean(r["citation_accuracy"] for r in rows), 4
        )
        summary["faithfulness"] = round(statistics.mean(r["faithfulness"] for r in rows), 4)
        summary["refusal_correctness"] = round(
            statistics.mean(1.0 if r["refusal_correct"] else 0.0 for r in rows), 4
        )
        if unanswerable:
            summary["unanswerable_refusal_rate"] = round(
                statistics.mean(1.0 if r["refused"] else 0.0 for r in unanswerable), 4
            )
        if answerable:
            summary["answerable_answer_rate"] = round(
                statistics.mean(0.0 if r["refused"] else 1.0 for r in answerable), 4
            )
    return {"summary": summary, "rows": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Citebook evaluation")
    parser.add_argument("--questions", default=str(ROOT / "data" / "eval" / "questions.jsonl"))
    parser.add_argument("--subset", choices=["ci"], default=None)
    parser.add_argument("--reindex", action="store_true")
    parser.add_argument("--retrieval-only", action="store_true")
    parser.add_argument("--out", default=None)
    parser.add_argument("--mode", default=None)
    parser.add_argument("--chunk-size", type=int, default=None)
    parser.add_argument("--fail-under-recall", type=float, default=None)
    args = parser.parse_args()

    reset_settings()
    settings = get_settings()
    if args.mode:
        settings.retrieval_mode = args.mode  # type: ignore[misc]
    if args.chunk_size:
        settings.chunk_size = args.chunk_size

    result = run_eval(
        Path(args.questions),
        settings=settings,
        subset=args.subset,
        reindex=args.reindex,
        generate=not args.retrieval_only,
    )
    text = json.dumps(result["summary"], indent=2)
    print(text)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    if args.fail_under_recall is not None:
        if result["summary"]["recall_at_k"] < args.fail_under_recall:
            raise SystemExit(
                f"recall@k {result['summary']['recall_at_k']} < gate {args.fail_under_recall}"
            )


if __name__ == "__main__":
    main()
