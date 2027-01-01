from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterator

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from citebook.config import Settings, get_settings

log = logging.getLogger(__name__)

SCHEMA_SQL = """
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    source_url TEXT NOT NULL,
    local_path TEXT,
    published DATE,
    retrieved_on DATE,
    content_hash TEXT NOT NULL,
    media_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'current',
    topics TEXT[] DEFAULT '{{}}',
    page_count INTEGER DEFAULT 0,
    indexed_at TIMESTAMPTZ DEFAULT now()
);

CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    section TEXT,
    page_start INTEGER,
    page_end INTEGER,
    text TEXT NOT NULL,
    embedding vector({dim}),
    tsv tsvector
);

CREATE INDEX IF NOT EXISTS chunks_doc_idx ON chunks(document_id);
CREATE INDEX IF NOT EXISTS chunks_tsv_idx ON chunks USING gin(tsv);

CREATE TABLE IF NOT EXISTS ingest_runs (
    id BIGSERIAL PRIMARY KEY,
    started_at TIMESTAMPTZ DEFAULT now(),
    finished_at TIMESTAMPTZ,
    chunk_size INTEGER,
    chunk_overlap INTEGER,
    embedding_backend TEXT,
    documents_seen INTEGER DEFAULT 0,
    documents_updated INTEGER DEFAULT 0,
    chunks_written INTEGER DEFAULT 0,
    status TEXT DEFAULT 'running',
    detail TEXT
);

CREATE TABLE IF NOT EXISTS ask_logs (
    id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ DEFAULT now(),
    question TEXT NOT NULL,
    refused BOOLEAN NOT NULL,
    latency_ms INTEGER,
    retrieval_hit BOOLEAN,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    retrieval_mode TEXT
);
"""


def connect(settings: Settings | None = None) -> psycopg.Connection:
    settings = settings or get_settings()
    conn = psycopg.connect(settings.database_url, row_factory=dict_row)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.commit()
    register_vector(conn)
    return conn


@contextmanager
def get_conn(settings: Settings | None = None) -> Iterator[psycopg.Connection]:
    conn = connect(settings)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_schema(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    sql = SCHEMA_SQL.format(dim=int(settings.embedding_dim))
    with get_conn(settings) as conn:
        conn.execute(sql)
        # HNSW cannot be created IF NOT EXISTS on older pgvector the same way; try.
        try:
            conn.execute(
                "CREATE INDEX IF NOT EXISTS chunks_embedding_idx "
                "ON chunks USING hnsw (embedding vector_cosine_ops)"
            )
        except Exception as exc:  # pragma: no cover - depends on pgvector version
            log.warning("hnsw index not created: %s", exc)
            conn.execute(
                "CREATE INDEX IF NOT EXISTS chunks_embedding_idx "
                "ON chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 50)"
            )
