# Citebook

Citation-first answers from public university documents.

Students lose time searching long, scattered PDFs: academic regulations, exam rules, attendance, backlog and re-appear rules, fee refunds, hostel rules, and placement pages. Citebook answers those questions from a small set of public Thapar Institute documents and cites the document, section, and page. If the official text does not support an answer, it says `not found in the official documents`.

This is a portfolio system, not an official Institute service. It stores no personal data.

## Users

- Students checking attendance, grades, hostel timings, refunds, and discipline rules
- Anyone who needs a pointer back to the official PDF or page, not a paraphrase with no source

The corpus is config-driven. `config/corpus.thapar.yaml` lists the current Thapar set. Another university can be plugged in by replacing that file and the files under `data/raw/`. Sources and dates are in [docs/SOURCES.md](docs/SOURCES.md).

## Architecture

```mermaid
flowchart LR
  UI[Web UI] --> API[FastAPI /ask /ingest /health]
  API --> Guard[Guardrails]
  Guard --> Ret[Hybrid retrieval]
  Ret --> PG[(Postgres + pgvector)]
  Ret --> LLM[Ollama or OpenAI-compatible LLM]
  Worker[Ingest worker] --> PG
  Worker --> Files[Public PDFs and HTML]
  API --> Prom[Prometheus /metrics]
```

`docker compose up` starts:

- `db`: Postgres 16 with pgvector
- `ollama` and `ollama-init`: local `qwen2.5:0.5b`
- `worker`: load, clean, chunk, embed, upsert
- `api`: FastAPI, OpenAPI at `/docs`, UI at `/`

Optional: `docker compose --profile observability up` adds Prometheus on `:9090` and Grafana on `:3000`.

## Quickstart

Needs Docker and Docker Compose. No paid API key.

```bash
git clone https://origin.cursor.com/git/harshpreet-singh/thapar-citebook.git
cd thapar-citebook
docker compose up --build
```

Then open http://localhost:8000

The first start downloads MiniLM and the Ollama model, then indexes 19 public documents. Ask a question such as "What is the hostel in-time for residents?"

Useful endpoints:

- `GET /health`
- `POST /ask` with `{"question":"...","stream":false}`
- `POST /ingest` with `{"force":false}`
- `GET /metrics`
- `GET /docs`

Local Python, if Postgres with pgvector is already running:

```bash
python -m venv .venv
source .venv/bin/activate
pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
export PYTHONPATH=src
export DATABASE_URL=postgresql://citebook:citebook@localhost:5432/citebook
export LLM_BACKEND=ollama
export LLM_BASE_URL=http://localhost:11434/v1
python -c "from citebook.ingest.pipeline import ingest_corpus; print(ingest_corpus())"
uvicorn citebook.api:app --reload --port 8000
```

CI and keyless tests use `EMBEDDING_BACKEND=hash` and `LLM_BACKEND=mock`.

To use a hosted OpenAI-compatible API instead of Ollama:

```bash
export LLM_BACKEND=openai
export LLM_BASE_URL=https://api.openai.com/v1
export LLM_API_KEY=...
export LLM_MODEL=gpt-4o-mini
```

## Design decisions

**Postgres + pgvector, not a separate vector DB.** Metadata, full-text search, and vectors live in one store. Hybrid retrieval is two SQL queries plus fusion.

**Hybrid retrieval is the default.** Dense MiniLM search handles paraphrase. Postgres `ts_rank_cd` handles rare tokens such as `CPUM` or `X grade`. Reciprocal rank fusion merges the two ranked lists. Current documents get a small boost so a superseded copy does not win on wording alone.

**The reranker is optional.** `cross-encoder/ms-marco-MiniLM-L-6-v2` is available as `RETRIEVAL_MODE=hybrid_rerank`. On this eval set it did not beat hybrid MRR and added hundreds of milliseconds. See the table below.

**Chunk size 180, overlap 40.** Size 320 had similar or slightly higher MRR on hybrid, but recall@6 dropped from 1.00 to 0.98. The smaller window kept the gold passage inside the top 6 more reliably.

**Refusal happens before generation.** Weak evidence, missing secrets, and unpublished figures never reach the model. The mock LLM used in CI cannot hide a retrieval miss.

**Ingest is idempotent.** Each document stores a SHA-256 of cleaned extracted text. Unchanged files are skipped. A changed hash deletes that document's chunks and writes new ones. A change of chunk size or embedding backend forces a full reindex.

**Citations are mandatory.** Every retrieved chunk carries title, section, page, URL, published date, and a stale flag. A document is stale if it is marked `superseded` or older than 1095 days.

**Guardrails.** 800-character questions, 30 requests per minute per IP, injection stripping on the question, and instruction-like lines removed from retrieved text.

## Evaluation

The labeled set is `data/eval/questions.jsonl`: 58 questions, 53 answerable, 5 unanswerable. It includes paraphrases, stale clauses, conflicting refund and hostel counts, and a prompt-injection question. Each answerable item has a gold answer and at least one gold passage.

A retrieval hit requires the gold document and either passage overlap or a matching page. Recall@6 and MRR are computed on the 53 answerable questions.

Measured on 2027-01-01 with MiniLM embeddings, chunk overlap 40, k=6:

| Config | Recall@6 | MRR | Retrieval p50 | Retrieval p95 |
| --- | ---: | ---: | ---: | ---: |
| dense, chunk 180 | 0.9434 | 0.6846 | 20.0 ms | 22.8 ms |
| hybrid, chunk 180 | 1.0000 | 0.9063 | 21.5 ms | 25.1 ms |
| hybrid + rerank, chunk 180 | 1.0000 | 0.7138 | 287.0 ms | 477.5 ms |
| dense, chunk 320 | 0.9434 | 0.5884 | 21.8 ms | 29.4 ms |
| hybrid, chunk 320 | 0.9811 | 0.9126 | 21.4 ms | 29.7 ms |
| hybrid + rerank, chunk 320 | 0.9811 | 0.7277 | 583.5 ms | 650.9 ms |

Dense-only missed q06 (CGPA to percentage), q20 (under 25% attendance), and q32 (medium of instruction). Hybrid retrieved a gold passage for every answerable question.

### Which configuration I would ship

Ship **hybrid, chunk 180, no reranker**.

- Recall@6 is 1.00. Hybrid chunk 320 is slightly higher on MRR (0.9126 vs 0.9063) but misses one answerable question.
- Latency stays around 22 ms. The reranker costs about 13x more time and lowers MRR on this set.
- Dense-only is a few milliseconds faster and loses recall.

Generation metrics below use the shipped retrieval config.

Mock LLM, used by CI and as the extractive fallback:

| Metric | Hybrid, chunk 180 |
| --- | ---: |
| Citation accuracy | 0.8966 |
| Faithfulness (lexical) | 0.8566 |
| Refusal correctness | 1.0000 |
| Unanswerable refusal rate | 1.0000 |
| Answerable answer rate | 1.0000 |
| End-to-end p50 / p95 | 23 ms / 30 ms |
| Estimated cost | $0 |

Local `qwen2.5:0.5b` through Ollama, same retrieval config, after the prompt and fallback fixes in [docs/FAILURES.md](docs/FAILURES.md):

| Metric | Hybrid, chunk 180 |
| --- | ---: |
| Citation accuracy | 0.7759 |
| Faithfulness (LLM judge + lexical) | 0.6973 |
| Refusal correctness | 0.8448 |
| Unanswerable refusal rate | 1.0000 |
| Answerable answer rate | 0.8302 |
| End-to-end p50 / p95 | 627 ms / 5432 ms |
| Prompt / completion tokens | 109998 / 2039 |
| Estimated cost | $0 |

The 0.5B model still refuses some answerable questions and sometimes cites an older regulations copy. Retrieval is the strong part of this system. Generation with the default local model is usable for a demo and weak for production. A larger OpenAI-compatible model is the upgrade path.

CI runs a 16-question subset with hash embeddings and the mock LLM. The retrieval gate fails if recall@6 on that subset drops below 0.70.

```bash
PYTHONPATH=src python -m citebook.eval.run --subset ci --retrieval-only --fail-under-recall 0.70
PYTHONPATH=src python -m citebook.eval.compare --out data/eval/runs/compare.json
```

Failure cases, with before/after numbers, are in [docs/FAILURES.md](docs/FAILURES.md). A request-level tour is in [docs/WALKTHROUGH.md](docs/WALKTHROUGH.md).

## Deploying on a free tier

A static host is not enough. The live stack needs:

- Postgres with the `pgvector` extension
- A container host for the FastAPI API and ingest worker
- Either Ollama with enough RAM for `qwen2.5:0.5b`, or an OpenAI-compatible API key

A practical free or cheap layout is one small VM running `docker compose`, or a managed Postgres that supports pgvector plus one web service for the API. Point `LLM_BASE_URL` at the model server. Keep the corpus public and do not add student records.

## Limitations

- Many eval questions are close to the source wording. Recall@6 = 1.00 on this set is not a claim about every student question.
- PDF extraction with `pypdf` leaves broken words (`requ ired`, `appear in g`). Retrieval still works; quoted answers can look messy.
- The default generator is a 0.5B local model. It can cite the right document and still pick the wrong clause.
- Citation accuracy checks the document named in the answer, not whether the quoted sentence is the gold clause. q32 can cite the 2026 regulations and still quote an unfair-means paragraph.
- No public Thapar PDF in this corpus states a programme-wise 2026-27 tuition fee or a one-offer placement rule. Those questions are labeled unanswerable.
- Older FAQ and 2016/2017 extracts are in the index on purpose. They are useful for conflict tests and dangerous if a generator ignores the stale flag.
- The disciplinary page includes public office-holder names. The app does not collect user identity.

## Roadmap

- Add a public placement-policy document if the Institute publishes one
- Score citations at passage level, not only document level
- Re-run generation eval on a larger local model
- Add a second university corpus YAML to prove the config path
- Persist Grafana dashboards for latency and refusal rate

## License

MIT. Copyright (c) 2027 Harshpreet Singh.
