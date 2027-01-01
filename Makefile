.PHONY: test unit up ci-up eval compare

unit:
	PYTHONPATH=src EMBEDDING_BACKEND=hash LLM_BACKEND=mock pytest -q tests

up:
	docker compose up --build

ci-up:
	docker compose -f docker-compose.ci.yml up --build

eval:
	PYTHONPATH=src python -m citebook.eval.run --reindex --out data/eval/runs/latest.json

compare:
	PYTHONPATH=src python -m citebook.eval.compare --out data/eval/runs/compare.json
