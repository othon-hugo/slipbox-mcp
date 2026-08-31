# Slipbox MCP Server - Automation Makefile
# Uses uv for fast dependency management and execution

PYTHON := python3
UV := uv

.DEFAULT_GOAL := help

.PHONY: help
help:
	@echo "Slipbox MCP - Available Makefile Targets:"
	@echo ""
	@echo "  make install     Install project and development dependencies in virtual environment"
	@echo "  make check       Run full verification pipeline (format-check, lint, typecheck, test)"
	@echo "  make test        Execute pytest test suite"
	@echo "  make test-cov    Execute pytest with test coverage report"
	@echo "  make lint        Run ruff linter checks"
	@echo "  make format      Auto-format code and fix lint issues with ruff"
	@echo "  make typecheck   Run mypy static type analysis"
	@echo "  make run         Start MCP server in stdio mode (default transport)"
	@echo "  make run-sse     Start MCP server in SSE transport mode on port 8000"
	@echo "  make clean       Remove virtual environments, caches, and build artifacts"
	@echo ""

.PHONY: install
install:
	$(UV) venv
	$(UV) pip install -e ".[dev]"

.PHONY: test
test:
	$(UV) run pytest -v

.PHONY: test-cov
test-cov:
	$(UV) run pytest --cov=slipbox_mcp --cov-report=term-missing -v

.PHONY: lint
lint:
	$(UV) run ruff check .
	$(UV) run ruff format --check .

.PHONY: format
format:
	$(UV) run ruff check --fix .
	$(UV) run ruff format .

.PHONY: typecheck
typecheck:
	$(UV) run mypy src tests

.PHONY: check
check: lint typecheck test
	@echo "[SUCCESS] All checks and tests passed cleanly."

.PHONY: run
run:
	$(UV) run slipbox-mcp

.PHONY: run-sse
run-sse:
	$(UV) run slipbox-mcp --transport sse --port 8000

.PHONY: clean
clean:
	rm -rf .venv
	rm -rf .pytest_cache
	rm -rf .mypy_cache
	rm -rf .ruff_cache
	rm -rf dist build *.egg-info
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.py[cod]" -delete
