from __future__ import annotations

import logging
from pathlib import Path

from citebook.config import Settings, get_settings
from citebook.corpus import Corpus, Source, load_corpus
from citebook.db import get_conn, init_schema
from citebook.embeddings import embed_texts
from citebook.ingest.chunk import chunk_pages
from citebook.ingest.clean import clean_pages
from citebook.ingest.loaders import load_source, pages_to_text
from citebook.textutil import content_hash

log = logging.getLogger(__name__)


def _source_path(source: Source, settings: Settings) -> Path:
    return Path(settings.data_dir) / source.path


def ingest_corpus(
    settings: Settings | None = None,
    corpus: Corpus | None = None,
    force: bool = False,
) -> dict:
    settings = settings or get_settings()
    corpus = corpus or load_corpus(settings=settings)
    init_schema(settings)

    seen = 0
    updated = 0
    chunks_written = 0

    with get_conn(settings) as conn:
        last = conn.execute(
            """
            SELECT chunk_size, chunk_overlap, embedding_backend
            FROM ingest_runs
            WHERE status = 'ok'
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()
        if last and (
            last["chunk_size"] != settings.chunk_size
            or last["chunk_overlap"] != settings.chunk_overlap
            or last["embedding_backend"] != settings.embedding_backend
        ):
            force = True
            log.info(
                "index settings changed; forcing reindex",
                extra={"event": "reindex"},
            )

        run = conn.execute(
            """
            INSERT INTO ingest_runs (chunk_size, chunk_overlap, embedding_backend, status)
            VALUES (%s, %s, %s, 'running')
            RETURNING id
            """,
            (settings.chunk_size, settings.chunk_overlap, settings.embedding_backend),
        ).fetchone()
        run_id = run["id"]

        for source in corpus.sources:
            seen += 1
            path = _source_path(source, settings)
            if not path.exists():
                log.warning("missing source file", extra={"doc_id": source.id, "event": "missing"})
                continue

            pages = clean_pages(load_source(path, source.kind))
            full_text = pages_to_text(pages)
            digest = content_hash(full_text)
            existing = conn.execute(
                "SELECT content_hash FROM documents WHERE id = %s", (source.id,)
            ).fetchone()

            if existing and existing["content_hash"] == digest and not force:
                # Still refresh metadata such as title/url/status.
                conn.execute(
                    """
                    UPDATE documents
                    SET title=%s, source_url=%s, published=%s, status=%s, topics=%s,
                        retrieved_on=%s, local_path=%s
                    WHERE id=%s
                    """,
                    (
                        source.title,
                        source.url,
                        source.published,
                        source.status,
                        source.topics,
                        corpus.retrieved_on,
                        str(path),
                        source.id,
                    ),
                )
                log.info("unchanged document skipped", extra={"doc_id": source.id, "event": "skip"})
                continue

            chunks = chunk_pages(pages, settings.chunk_size, settings.chunk_overlap)
            vectors = embed_texts([c.text for c in chunks], settings)

            conn.execute("DELETE FROM chunks WHERE document_id = %s", (source.id,))
            conn.execute(
                """
                INSERT INTO documents (
                    id, title, source_url, local_path, published, retrieved_on,
                    content_hash, media_type, status, topics, page_count, indexed_at
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, now())
                ON CONFLICT (id) DO UPDATE SET
                    title=EXCLUDED.title,
                    source_url=EXCLUDED.source_url,
                    local_path=EXCLUDED.local_path,
                    published=EXCLUDED.published,
                    retrieved_on=EXCLUDED.retrieved_on,
                    content_hash=EXCLUDED.content_hash,
                    media_type=EXCLUDED.media_type,
                    status=EXCLUDED.status,
                    topics=EXCLUDED.topics,
                    page_count=EXCLUDED.page_count,
                    indexed_at=now()
                """,
                (
                    source.id,
                    source.title,
                    source.url,
                    str(path),
                    source.published,
                    corpus.retrieved_on,
                    digest,
                    source.kind,
                    source.status,
                    source.topics,
                    len(pages),
                ),
            )
            for chunk, vector in zip(chunks, vectors):
                chunk_id = f"{source.id}:{settings.chunk_size}:{chunk.chunk_index}"
                conn.execute(
                    """
                    INSERT INTO chunks (
                        id, document_id, chunk_index, section, page_start, page_end,
                        text, embedding, tsv
                    ) VALUES (
                        %s,%s,%s,%s,%s,%s,%s,%s, to_tsvector('english', %s)
                    )
                    """,
                    (
                        chunk_id,
                        source.id,
                        chunk.chunk_index,
                        chunk.section,
                        chunk.page_start,
                        chunk.page_end,
                        chunk.text,
                        vector.tolist(),
                        chunk.text,
                    ),
                )
            updated += 1
            chunks_written += len(chunks)
            log.info(
                "indexed document",
                extra={"doc_id": source.id, "event": "indexed"},
            )

        conn.execute(
            """
            UPDATE ingest_runs
            SET finished_at=now(), documents_seen=%s, documents_updated=%s,
                chunks_written=%s, status='ok'
            WHERE id=%s
            """,
            (seen, updated, chunks_written, run_id),
        )

    return {
        "documents_seen": seen,
        "documents_updated": updated,
        "chunks_written": chunks_written,
        "chunk_size": settings.chunk_size,
        "embedding_backend": settings.embedding_backend,
    }
