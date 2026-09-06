.PHONY: all install test lint format typecheck check run sync clean

all: check

install:
	uv sync --extra dev

test:
	uv run python -m pytest tests/ -v

lint:
	uv run isort --check src tests
	uv run ruff check .

format:
	uv run isort src tests
	uv run ruff format src tests

typecheck:
	uv run mypy src tests

check: lint typecheck test

run:
	uv run slipbox-mcp --path .

sync:
	uv run slipbox-mcp --path . --sync-db

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage
