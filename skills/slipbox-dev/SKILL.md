---
name: slipbox-dev
description: Internal engineering workflow, coding standards, layer rules, and test verification practices for developers and agents working on the Slipbox MCP codebase.
---

# Slipbox MCP Developer Guide

This skill provides internal development instructions, architecture rules, testing guidelines, and quality assurance commands for developing the Slipbox MCP Beta codebase.

## 1. Core Engineering Principles

When writing or modifying code in this repository, you must strictly adhere to the following project standards:

1. **Clean Architecture**: Follow the four concentric layers defined in `.agents/rules/clean-architecture.md`. The Domain layer is pure and has zero external dependencies on I/O.
2. **Domain-Driven Design (DDD)**: Adhere to `.agents/rules/domain-modeling.md`. Avoid primitive obsession. Use immutable Value Objects (`NoteId`, `Slug`, `NoteAbstract`, `Wikilink`, `Tag`), strict Enums, and the Specification/Rule Object Pattern for policies.
3. **Readable Code Principles**: Follow `.agents/skills/readable-code-principles/SKILL.md`. Adhere to the Stepdown Rule, Universal Named Arguments for 2+ arguments, zero magic literals, and single-level-of-abstraction functions.
4. **Resilient Service Design**: Follow `.agents/skills/resilient-service-design/SKILL.md`. Implement two-phase atomic writes with automatic compensating rollbacks, fail-fast validations, and strict path boundary checks.
5. **CommonMark AST Engine**: Follow `.agents/rules/ast-parser.md`. Never use regex to parse documents; use `markdown-it-py` with dedicated tokens.
6. **Strict Emoji Prohibition**: Zero emojis across all code, docstrings, tests, commit messages, and logs.

---

## 2. Layer Structure Quick Reference

```text
src/slipbox/
├── domain/         # Zero I/O. Enums, Value Objects, Models, Events, Policies, Repository Protocols
├── application/    # Use cases, Commands, Queries, DTOs, Normalization Services
├── infrastructure/ # markdown-it-py parser, Atomic filesystem I/O, SQLite Read Model
└── interfaces/     # FastMCP server, CLI entrypoint
```

---

## 3. Essential Development Commands

All development tasks use `uv`:

```bash
# Run all unit tests
uv run pytest tests/unit/ -v

# Run domain tests (pure in-memory, instant)
uv run pytest tests/unit/domain/ -v

# Run integration tests
uv run pytest tests/integration/ -v

# Run full test suite with coverage
uv run pytest -v

# Run strict type checking
uv run mypy --strict src tests

# Run linter
uv run ruff check .

# Fix lint issues automatically
uv run ruff check --fix .

# Check code formatting
uv run ruff format --check .

# Apply code formatting
uv run ruff format .
```

---

## 4. Git Commit Conventions

All commits must follow the Conventional Commits specification with no emojis:

- `feat(domain): ...`
- `feat(parser): ...`
- `feat(fs): ...`
- `feat(db): ...`
- `feat(app): ...`
- `feat(mcp): ...`
- `feat(cli): ...`
- `test(...): ...`
- `refactor(...): ...`
- `chore(...): ...`
- `docs(...): ...`
