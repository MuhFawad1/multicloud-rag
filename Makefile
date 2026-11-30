.DEFAULT_GOAL := help
HARNESS ?= ../agent-eval-harness

help: ## Show targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

test: ## ruff, mypy --strict, pytest
	uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q

serve: ## Run the service locally (local retrieval, scripted generation) on :8080
	uv run uvicorn multicloud_rag.api:app --port 8080

eval: ## Policy suite against a running service (needs agent-eval-harness checked out at HARNESS)
	cd $(HARNESS) && uv run agent-eval run $(CURDIR)/evals/suites -a $(CURDIR)/evals/agents/local.yaml

e2e: ## Service + real llm-gateway image (mock upstreams), then the end-to-end checks
	docker compose -f deploy/compose/compose.yaml up -d --build --wait
	python3 deploy/compose/e2e.py; status=$$?; docker compose -f deploy/compose/compose.yaml down; exit $$status

sections: ## Export the corpus as one file per section for each cloud's ingestion
	uv run python scripts/export_sections.py

.PHONY: help test serve eval e2e sections
