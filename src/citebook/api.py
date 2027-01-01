from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from citebook.answer import answer_question, stream_answer
from citebook.config import get_settings
from citebook.db import get_conn, init_schema
from citebook.guardrails import get_limiter, validate_question
from citebook.ingest.pipeline import ingest_corpus
from citebook.logging_setup import setup_logging
from citebook.metrics import INDEXED_CHUNKS, RATE_LIMITED, metrics_payload

settings = get_settings()
setup_logging(settings.log_level)
log = logging.getLogger("citebook.api")

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="Citebook",
    description="Citation-first assistant over public university documents.",
    version="0.1.0",
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    stream: bool = False


class IngestRequest(BaseModel):
    force: bool = False


@app.on_event("startup")
def _startup() -> None:
    init_schema()
    try:
        with get_conn() as conn:
            row = conn.execute("SELECT count(*) AS n FROM chunks").fetchone()
            INDEXED_CHUNKS.set(int(row["n"]))
    except Exception as exc:
        log.warning("startup index count failed: %s", exc)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    response = await call_next(request)
    response.headers["x-request-id"] = request_id
    return response


def _client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@app.get("/health")
def health() -> dict:
    db_ok = False
    chunks = 0
    docs = 0
    try:
        with get_conn() as conn:
            docs = int(conn.execute("SELECT count(*) AS n FROM documents").fetchone()["n"])
            chunks = int(conn.execute("SELECT count(*) AS n FROM chunks").fetchone()["n"])
            db_ok = True
            INDEXED_CHUNKS.set(chunks)
    except Exception as exc:
        log.warning("health db check failed: %s", exc)
    status = "ok" if db_ok else "degraded"
    return {
        "status": status,
        "database": db_ok,
        "documents": docs,
        "chunks": chunks,
        "llm_backend": settings.llm_backend,
        "embedding_backend": settings.embedding_backend,
        "retrieval_mode": settings.retrieval_mode,
    }


@app.post("/ingest")
def ingest(body: IngestRequest | None = None) -> dict:
    force = bool(body.force) if body else False
    result = ingest_corpus(force=force)
    INDEXED_CHUNKS.set(_chunk_count())
    return result


@app.post("/ask")
async def ask(body: AskRequest, request: Request):
    limiter = get_limiter()
    if not limiter.allow(_client_key(request)):
        RATE_LIMITED.inc()
        raise HTTPException(status_code=429, detail="rate limit exceeded")
    try:
        validate_question(body.question)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if body.stream:
        def event_stream():
            for item in stream_answer(body.question):
                yield f"data: {json.dumps(item)}\n\n"

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    result = answer_question(body.question)
    return result


@app.get("/metrics")
def metrics() -> Response:
    payload, content_type = metrics_payload()
    return Response(content=payload, media_type=content_type)


@app.get("/")
def ui() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _chunk_count() -> int:
    with get_conn() as conn:
        return int(conn.execute("SELECT count(*) AS n FROM chunks").fetchone()["n"])


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    log.exception("unhandled error on %s", request.url.path)
    return JSONResponse(status_code=500, content={"detail": "internal error"})
