.PHONY: install venv venv-install format lint typecheck test check ui-install ui-dev ui-build server ui cli cli-local cli-dry on

export PYTHONDONTWRITEBYTECODE := 1
export PYTHONUNBUFFERED := 1

VENV_DIR := .venv
VENV_PYTHON := $(VENV_DIR)/bin/python
VENV_PIP := $(VENV_DIR)/bin/pip
TOPIC ?= "Python asyncio basics"

venv:
	python3 -m venv $(VENV_DIR)

venv-install: venv
	$(VENV_PIP) install -e ".[dev,ui]"

install:
	pip install -e ".[dev,ui]"

format:
	ruff format src tests

lint:
	ruff check src tests

typecheck:
	mypy --strict src

test:
	pytest tests/ -v --cov=src --cov-report=term-missing --cov-fail-under=80

check: lint typecheck
	ruff format --check src tests

ui-install:
	cd ui && npm install

ui-dev:
	cd ui && npm run dev

ui-build:
	cd ui && npm run build

server:
	PYTHONPATH=. python -m src.server.cli

## CLI targets using venv (avoids sys.path conflicts with other editable installs)
# make cli           — send pipeline to running server (events visible in UI)
# make cli-local     — run pipeline directly in venv (no UI events)
# make cli-dry       — dry-run, shows resolved config (no LLM calls)
SERVER_URL ?= http://localhost:4000

cli: ## Run pipeline via server so events appear in the AgentSwarm Visualizer
	@echo "Starting pipeline for topic: $(TOPIC)"
	@RUN_ID=$$(curl -sf -X POST $(SERVER_URL)/api/generate \
	  -H "Content-Type: application/json" \
	  -d '{"topic": $(TOPIC)}' | python3 -c "import sys,json; print(json.load(sys.stdin)['run_id'])") || \
	  (echo "ERROR: Could not reach server at $(SERVER_URL). Run 'make server' first." && exit 1); \
	echo "Run ID: $$RUN_ID — watch progress at http://localhost:5173"; \
	while true; do \
	  RESPONSE=$$(curl -sf $(SERVER_URL)/api/runs/$$RUN_ID 2>/dev/null) || \
	    (echo "ERROR: Run $$RUN_ID not found on server (server may have restarted). Aborting."; exit 1); \
	  STATUS=$$(printf '%s' "$$RESPONSE" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['status'])"); \
	  echo "  status: $$STATUS"; \
	  if [ "$$STATUS" = "completed" ]; then \
	    OUTPUT=$$(printf '%s' "$$RESPONSE" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('output_path',''))"); \
	    echo "Done: $$OUTPUT"; break; \
	  elif [ "$$STATUS" = "failed" ]; then \
	    ERROR=$$(printf '%s' "$$RESPONSE" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('error',''))"); \
	    echo "FAILED: $$ERROR"; exit 1; \
	  fi; \
	  sleep 15; \
	done

cli-local: venv-install ## Run pipeline directly in venv (no UI events, no server needed)
	$(VENV_PYTHON) -c 'from src.cli import app; import sys; sys.argv = ["agentswarm", "generate", $(TOPIC)]; app()'

cli-dry: venv-install ## Dry-run: show resolved config without running LLM
	$(VENV_PYTHON) -c 'from src.cli import app; import sys; sys.argv = ["agentswarm", "generate", $(TOPIC), "--dry-run"]; app()'

ui: server ui-dev
