# Atalhos do projeto (Linux/macOS/Git Bash). No PowerShell use scripts/check.ps1.
.PHONY: install check lint format typecheck test up up-fake down logs e2e e2e-front eval

install:
	uv sync --all-packages

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff format .
	uv run ruff check . --fix

typecheck:
	uv run mypy

test:
	uv run pytest

check: lint typecheck test
	cd frontend && npm ci && npm run lint && npm run format:check && npm run typecheck && npm test

up:
	docker compose up --build -d

up-fake:
	LLM_MODE=fake docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f

e2e:
	uv run pytest tests_e2e -m e2e

e2e-front:
	cd frontend && npm run test:e2e

eval:
	uv run pytest tests_e2e/eval -m live -s
