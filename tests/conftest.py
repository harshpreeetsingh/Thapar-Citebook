import os

os.environ.setdefault("EMBEDDING_BACKEND", "hash")
os.environ.setdefault("LLM_BACKEND", "mock")
os.environ.setdefault("RERANKER_ENABLED", "false")
