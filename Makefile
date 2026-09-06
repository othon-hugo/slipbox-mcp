.PHONY: all install test lint format typecheck check run sync clean

all: check

install:
	uv sync --extra dev

test:
	uv run python -m pytest tests/ -v

lint:
	ruff check .

format:
	ruff format .

typecheck:
	mypy src tests

check: lint typecheck test

run:
	uv run slipbox-mcp

sync:
	uv run slipbox-mcp --sync-db

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage
