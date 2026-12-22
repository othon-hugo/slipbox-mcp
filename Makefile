.PHONY: all update install test lint format typecheck check run sync clean

all: check

update:
	uv sync --extra dev

install:
	uv tool install --editable . --force

test:
	uv run python -m pytest tests/ -v

lint:
	uv run isort --check src tests
	uv run ruff check src tests

format:
	uv run isort src tests
	uv run ruff format src tests

typecheck:
	uv run mypy src tests

check: lint typecheck test

SLIPBOX_PATH ?= $(or $(path),$(VAULT),.)

run:
	uv run slipbox-mcp --path $(SLIPBOX_PATH)

sync:
	uv run slipbox-mcp --path $(SLIPBOX_PATH) --sync-db

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage
