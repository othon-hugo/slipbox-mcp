# Contributing to Slipbox MCP

This guide is the single, self-contained engineering reference for everyone contributing to **Slipbox MCP** — both human developers and AI agents.

## 1. Repository Layout

- **`src/slipbox/`**: Four-layer Clean Architecture Python package (`domain/`, `application/`, `infrastructure/`, `interfaces/`).
- **`src/slipbox/_assets/vault_kit/`**: Distributable agent protocol, rules, skills, and workflows shipped inside the Python package for **Slipbox vault users**.
- **`tests/`**: Stratified test suite mirroring `src/slipbox/` (`unit/`, `integration/`, `e2e/`).
- **`docs/`**: Design specifications and implementation plans (when present).
- **`AGENTS.md`**: Short repository protocol pointing humans and agents to this guide.

## 2. Clean Architecture & Layer Rules

The codebase is organized into four concentric layers with strict Dependency Inversion:

```text
src/slipbox/
├── domain/         # Pure business rules & aggregates (zero I/O)
├── application/    # Use cases, commands, queries, services, DTOs
├── infrastructure/ # AST parser, atomic filesystem, SQLite read model, assets, client registry
└── interfaces/     # FastMCP server + prompts + entrypoint (mcp/) and Typer CLI (cli/)
```

### Layer Boundaries

- **Domain (`src/slipbox/domain/`)**
  - **Purity**: zero I/O (`open()`, `Path.exists()`, `os.remove()`, network, SQLite). External existence checks must be injected through `PolicyContext.file_exists_lookup`.
  - **Never import** from `application`, `infrastructure`, or `interfaces`.
  - Contains `enums.py`, `value_objects.py`, `models.py`, `events.py`, `markdown_sections.py`, `repositories.py` (abstract `Protocol` interfaces), and `policies/` (`base.py`, `metadata_rules.py`, `content_rules.py`, `backmatter_rules.py`, `composite.py`).
- **Application (`src/slipbox/application/`)**
  - Orchestrates domain objects, commands (single & batch), queries, DTOs (`ToolResult[T]`), and application services (`kit_provisioning.py`, `mcp_config.py`, `normalization.py`, `sync.py`).
  - Interacts with storage through domain `Protocol` interfaces; **never import** from `interfaces`.
- **Infrastructure (`src/slipbox/infrastructure/`)**
  - Concrete adapters: `parser/` (`markdown-it-py`), `filesystem/` (two-phase atomic I/O, backups, repositories), `database/` (SQLite WAL read model + event projector), `assets/` (`importlib.resources` loader for `src/slipbox/_assets/vault_kit/`), `clients/` (multi-platform MCP client registry), and `config.py`.
  - Markdown files on disk are the **sole source of truth**. `.slipbox.db` is strictly an ephemeral read model, fully rebuildable from disk.
- **Interfaces (`src/slipbox/interfaces/`)**
  - Thin facades (`mcp/` and `cli/`): parse input, invoke application use cases, and return compact serialized results.
  - Keep CLI context initialization lazy (`get_cli_context`) so global commands (`kit list`, `mcp clients`, `mcp snippet`) never create vault directories or `.slipbox.db` in the working directory.

## 3. Domain Modeling Invariants

- **Zero Primitive Obsession**: wrap domain concepts with invariants in immutable `@dataclass(frozen=True)` value objects:
  - `NoteId`: strict 14-digit numeric string (`YYYYMMDDHHMMSS`), monotonic and immutable.
  - `Slug`: normalized lowercase kebab-case (`[a-z0-9-]+`) via `unidecode`.
  - `NoteAbstract`: summary strictly between 100 and 300 characters.
  - `TimestampDate`: validated `YYYY-MM-DD HH:MM:SS` matching `NoteId` digits.
  - `Wikilink`: `[[target]]` or `[[target|alias]]` distinguishing file anchors from conceptual terms.
  - `Tag`: normalized lowercase kebab-case, supporting nested paths (`cat/subcat`).
- **Sub-Second Monotonic IDs**: `MonotonicIdGenerator` increments monotonically when `current_timestamp <= last_timestamp` so batch operations never collide.
- **Collision Disambiguation**: loose `identifier` resolution matches (1) exact 14-digit `NoteId`, (2) exact vault-relative path, (3) slug. Multiple slug matches must fail with an explicit ambiguity error listing candidates.
- **Specification / Rule Object / Notification Pattern**: each `NoteRule` evaluates without I/O and returns `list[PolicyViolation]` with severity (`ERROR` or `WARNING`) and an actionable `suggested_action`. Promotion to `notes/` requires zero `ERROR` violations.
- **Strict Relative Paths**: internal references, links, SQLite records, and tool outputs store normalized vault-relative paths (`folder/filename.md`). Absolute paths and traversal attempts (`..`) are rejected at the boundary.

## 4. CommonMark AST Parsing Rules

- Use **`markdown-it-py`** for all document parsing and structural mutations.
- **Never** use regex for whole-document parsing, frontmatter extraction, heading detection, or link extraction. Regex is strictly restricted to targeted prose replacement (`patch_body_pattern`).
- **Specialized syntax**:
  - YAML frontmatter delimited by `---` and validated via `pyyaml`.
  - Backmatter blocks delimited at column 0 (`%% link-block`, `%% glossary-block`, closing `%%`) parsed into dedicated AST tokens (`slipbox_block_open`, `slipbox_block_close`).
  - Wikilinks (`[[target]]`, `[[target|display]]`) parsed as custom inline tokens.
- **Lossless round-trip & surgical updates**: parsing and re-serializing a valid note must preserve comments and formatting without unintended whitespace or line-ending drift.

## 5. Resilience, Safety & Fail-Fast Standards

- **Two-Phase Atomic Writes**: write to a sibling temporary file (`.tmp.PID.UUID`), `flush()` + `os.fsync()`, and swap via `os.replace()`. Always clean up temporary files on error.
- **Multi-File Rollback**: use `MultiFileAtomicContext` for operations touching multiple files (such as `rename_note_slug` or `kit install`). Any intermediate failure rolls back all previously modified files.
- **Collision-Free Backups**: allocate UTC timestamped backups (`<file>.bak.<YYYYMMDDTHHMMSSZ>`, suffixing `.1`, `.2`, ... on collision) via `allocate_backup_path()` before overwriting customized files or existing client JSON configs.
- **Fail Closed & Fail Fast**:
  - Do not add silent fallbacks or backward-compatibility shims for internal contracts.
  - Validate required dependencies and parameters immediately at construction (`__init__` / `__post_init__`).
  - If a JSON client config or kit manifest is corrupted or has an unsupported schema, abort with an actionable error without touching the file.
  - Do not guess missing platform requirements (for example, `APPDATA` on Windows) or fall back to arbitrary binaries on `PATH` when a specific environment binary is expected.

## 6. Code Readability & Quality Standards

- **Stepdown Rule**: order files from high to low abstraction — module docstring, imports (stdlib / third-party / internal), `Final` constants and `StrEnum` types, `__all__`, public API, and private helpers (`_prefix`) below their callers.
- **Class Member Order**: fields -> `__init__`/`__post_init__` -> `@property` -> public methods -> private helpers.
- **Single Level of Abstraction & Complexity**: keep functions focused, shallow (max nesting 2-3 levels with isolated guard clauses and a blank line before `return`), and within **McCabe complexity <= 5** (enforced by `ruff`).
- **Command-Query Separation (CQS)**: separate pure planning/inspection functions (`plan_*`, `inspect_*`) from side-effecting commands (`apply_*`, `write_*`). Avoid boolean flag parameters that toggle behavior — prefer explicit `StrEnum` policies.
- **Named Arguments**: always use keyword arguments when calling functions or constructors with 2+ arguments or literal flags.
- **Zero Magic Literals**: centralize names, limits, regexes, and env vars (`SLIPBOX_PATH`) as typed constants or enums.
- **Strict Typing**: annotate all functions and public signatures cleanly (enforced by `mypy src tests`). Avoid `Any` in domain/public contracts.
- **Zero Emojis**: no emojis anywhere in code, docstrings, comments, tests, logs, documentation, or commit messages.
- **Why, Not What**: keep comments brief and focused on rationale and invariants rather than restating code.

## 7. Testing Workflow (TDD, F.I.R.S.T. & AAA)

Follow the **Red-Green-Refactor** cycle for every feature, bugfix, or refactor:

1. **Red**: write a failing test specifying the expected behavior or invariant and verify it fails for the right reason.
2. **Green**: write the minimum production code needed to make the test pass.
3. **Refactor**: remove duplication, verify readability/typing/complexity, and keep tests green.

### Suite Layout

```text
tests/
├── unit/
│   ├── domain/                # Pure in-memory domain tests (zero I/O)
│   ├── application/           # Use cases and services with isolated stubs/temp vaults
│   ├── infrastructure/        # Parser, asset loader, client registry, backup helpers
│   └── interfaces/            # CLI commands and MCP entrypoint tests
├── integration/
│   ├── filesystem/            # Atomic I/O, kit install/rollback, repositories (tmp_path)
│   └── database/              # SQLite WAL schema, event projector, query service
└── e2e/                       # Full MCPServer tool, resource, and prompt tests
```

### Test Standards

- **F.I.R.S.T.**: Fast, Independent, Repeatable (inject timestamps, platform, `home_dir`, and executables instead of relying on host state), Self-Validating, Timely.
- **Arrange-Act-Assert (AAA)**: visually separate setup, action, and assertions with blank lines.
- **Descriptive Names**: state unit, scenario, and expected outcome (for example, `test_plan_fails_closed_on_corrupted_manifest`).
- **One Behavior per Test**: avoid mixing unrelated assertions in a single test function.

## 8. Development & Verification Commands

Run these checks before opening a PR or committing:

```bash
# Install / sync development environment
make update          # or: uv sync --extra dev

# Run all quality gates (isort, ruff, mypy src tests, pytest)
make check

# Individual checks
uv run isort --check src tests
uv run ruff check src tests
uv run ruff format --check .
uv run mypy src tests
uv run python -m pytest tests/ -v

# Auto-format code
make format          # or: uv run isort src tests && uv run ruff format src tests
```

To verify packaging changes:

```bash
uv build --out-dir /tmp/slipbox-dist
```

Confirm both the `.whl` and `.tar.gz` include all files under `slipbox/_assets/vault_kit/` and run a quick smoke test from a temporary virtual environment outside the repository.

## 9. Git Commit Conventions

Use **Conventional Commits** with zero emojis and atomic, focused commits:

- `feat(domain|parser|fs|db|app|mcp|cli): ...`
- `fix(...): ...`
- `refactor(...): ...`
- `test(...): ...`
- `docs(...): ...`
- `chore(...): ...`
