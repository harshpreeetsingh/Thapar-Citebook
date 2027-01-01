from __future__ import annotations

import logging
import os
import time

from citebook.config import get_settings, reset_settings
from citebook.db import init_schema
from citebook.ingest.pipeline import ingest_corpus
from citebook.logging_setup import setup_logging

log = logging.getLogger("citebook.worker")


def wait_for_db(retries: int = 30, delay: float = 2.0) -> None:
    last = None
    for _ in range(retries):
        try:
            init_schema()
            return
        except Exception as exc:
            last = exc
            time.sleep(delay)
    raise RuntimeError(f"database not ready: {last}")


def main() -> None:
    reset_settings()
    settings = get_settings()
    setup_logging(settings.log_level)
    wait_for_db()
    force = os.getenv("INGEST_FORCE", "false").lower() == "true"
    log.info("starting ingestion")
    result = ingest_corpus(force=force)
    log.info("ingestion finished: %s", result)
    # Stay alive so compose healthchecks and operators can re-run via /ingest.
    interval = int(os.getenv("WORKER_POLL_SECONDS", "0"))
    if interval <= 0:
        while True:
            time.sleep(3600)
    while True:
        time.sleep(interval)
        ingest_corpus(force=False)


if __name__ == "__main__":
    main()
