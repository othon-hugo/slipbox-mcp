.PHONY: all install test lint format typecheck check run sync clean isort

all: check

install:
	uv sync --extra dev

test:
	uv run python -m pytest tests/ -v

isort:
	uv run isort src tests

lint:
	uv run isort --check src tests
	uv run ruff check .

format: isort
	uv run ruff format .

typecheck:
	uv run mypy src tests

check: lint typecheck test

run:
	uv run slipbox-mcp

sync:
	uv run slipbox-mcp --sync-db

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage
