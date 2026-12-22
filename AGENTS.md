# Slipbox MCP — Repository Engineering Protocol (`AGENTS.md`)

This repository implements the **Slipbox MCP server** (`slipbox-mcp`) and **administrative CLI** (`slipbox-cli`) for managing Zettelkasten knowledge vaults.

## Directory Boundaries

- **`.agents/`**: Engineering rules and developer skills for working on **this codebase** (`clean-architecture.md`, `domain-modeling.md`, `ast-parser.md`, `tdd-workflow.md`, `slipbox-dev`, `readable-code-principles`, `resilient-service-design`).
- **`src/slipbox/`**: Four-layer Clean Architecture Python package (`domain/`, `application/`, `infrastructure/`, `interfaces/`).
- **`tests/`**: Stratified test suite mirroring `src/slipbox/` (`unit/`, `integration/`, `e2e/`).
- **`docs/`**: Design specifications (`docs/specs/`) and implementation plans (`docs/plans/`).
- **`src/slipbox/_assets/vault_kit/`**: Distributable agent protocol, rules, skills, and workflows intended for **Slipbox vault users** (`AGENTS.template.md`, `agents/`, `rules/`, `skills/`, `workflows/`).

## Core Engineering Standards

1. **Clean Architecture**: `domain/` is pure (zero I/O); `application/` orchestrates use cases; `infrastructure/` adapts filesystem, AST parser, and SQLite; `interfaces/` exposes `mcp/` and `cli/`.
2. **Code Quality**: Follow `.agents/skills/slipbox-dev/SKILL.md` — McCabe complexity <= 5 (`ruff check .`), strict typing (`mypy src`), named arguments for 2+ args, zero emojis across code, tests, docs, and commits.
3. **Verification**: Before committing, run `pytest -v`, `mypy src`, `ruff check .`, and `ruff format --check .`.
4. **Conventional Commits**: Use `feat(...)`, `fix(...)`, `refactor(...)`, `test(...)`, `docs(...)`, `chore(...)` with zero emojis.
