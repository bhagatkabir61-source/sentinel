.PHONY: help install up down logs test lint typecheck fmt

help:  ## Show the available commands
	@grep -E '^[a-z]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-10s %s\\n", $$1, $$2}'

install:  ## Install dependencies and the pre-commit hook
	uv sync
	uv run pre-commit install

up:  ## Start the API and Postgres
	docker compose up --build -d

down:  ## Stop everything
	docker compose down

logs:  ## Follow the logs
	docker compose logs -f

test:  ## Run the tests
	uv run pytest

lint:  ## Check style and types
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy

typecheck:  ## Check types only
	uv run mypy

fmt:  ## Format the code
	uv run ruff check --fix .
	uv run ruff format .
