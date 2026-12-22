# Slipbox MCP

Model Context Protocol (MCP) server and administrative CLI for granular searching, structured editing, and integrity-preserving note management in digital Zettelkasten knowledge bases.

Built with Clean Architecture (4 layers), Domain-Driven Design (DDD), Specification/Rule Object policies, CommonMark AST parsing via `markdown-it-py`, and an ephemeral SQLite Read Model (WAL mode) synchronized via Domain Events.

## Why Slipbox MCP?

Letting a general-purpose AI loose on a Markdown vault with raw file tools is a lot like hiring an overly enthusiastic intern and handing them a chainsaw:

- You ask for one atomic note on _TCP_. You get a 300-word bullet list, twelve rocket emojis, four `[[wikilinks]]` pointing to notes that only exist in the model's imagination, and an unquoted Mermaid diagram that makes Obsidian cry.
- You ask to rename one file. Nineteen backlinks quietly die in the dark.
- You ask to add five links to a 10,000-character note. The agent reads and rewrites the entire file five times in a row, turning your token budget into a bonfire.
- You ask to check twenty drafts in `inbox/`. The agent either burns twenty sequential turns or tries to smuggle a rogue `python3 -c` one-liner past your guardrails.

**Slipbox MCP turns wishful prompt engineering into executable domain invariants:**

- **Hard gates, not polite suggestions**: Drafts land safely in `inbox/` with advisory warnings; nothing enters `notes/` until `PermanentNotePolicy` signs off (monotonic 14-digit IDs, 100-300 char abstracts, >= 1,000-char prose floor with an 8,000-char depth advisory, backmatter-only links, column-0 delimiters, double-quoted Mermaid labels, bounded callouts, and zero emojis).
- **Token-conscious by design**: Mutation tools return compact summaries instead of echoing 10,000 characters of prose back into context. `search_notes` is compact by default, `inspect_note` + `replace_section` work on individual headings, and batch tools (`add_note_links`, `add_glossary_terms`, `audit_notes`, `promote_notes`) turn 20 round-trips into one.
- **Crash-safe and lock-in free**: Plain Markdown files on disk remain the sole source of truth, written via two-phase atomic writes (`fsync` + `os.replace`) with compensating rollbacks. The SQLite index is purely an ephemeral read model — delete `.slipbox.db` anytime and rebuild it in a second.

## Architectural Principles

The server is organized into four concentric layers following strict Dependency Inversion:

```text
src/slipbox/
├── domain/                  # Pure business rules & aggregates (zero I/O)
│   ├── models.py            # Note, NoteMetadata, NoteBody, CanvasMap, LinkEntry, GlossaryEntry
│   ├── value_objects.py     # NoteId, Slug, NoteAbstract, TimestampDate, Wikilink, Tag
│   ├── markdown_sections.py # Pure heading/section extraction and replacement
│   ├── policies/            # Modular Rule Objects & Composite Policies
│   │   ├── base.py          # PolicyViolation, PolicyContext, NoteRule, ViolationSeverity
│   │   ├── metadata_rules.py# MonotonicId, IdDate, Filename, TitleConsistency, Abstract, Tag
│   │   ├── content_rules.py # MarkdownSyntax, BodyLength, NoInlineLinks, NoEmojis, Mermaid, Callout
│   │   ├── backmatter_rules.py # ColumnZeroDelimiters, LinkBlockAnchors, GlossaryBlock
│   │   └── composite.py     # PermanentNotePolicy, FleetingNotePolicy
│   ├── events.py            # Domain Events for state transitions
│   ├── repositories.py      # Abstract Repository Protocols
│   └── enums.py             # SupportedLanguage, VaultFolder, FolderScope, UpdateModes
├── application/             # Use Cases, Application Services, and DTOs
│   ├── commands/            # Lifecycle, granular/section updates, single & batch blocks, canvas
│   ├── queries/             # Inspection, connection tracing, single & batch policy auditing
│   ├── services/            # Markdown AST normalization
│   └── dtos.py              # ToolResult, NoteDTO, NoteMutationSummaryDTO, CreateNoteDTO
├── infrastructure/          # External adapters, persistence, and parsers
│   ├── filesystem/          # Two-phase atomic file writes, crash rollback context
│   ├── parser/              # CommonMark AST engine, tokenizer plugins, round-trip serializer
│   ├── database/            # SQLite read model, WAL mode, event projector, query service
│   └── config.py            # Vault directory layout and path resolution
└── interfaces/              # Delivery mechanisms
    ├── mcp/                 # FastMCP server, entrypoint (slipbox-mcp), tool catalog, resources
    └── cli/                 # Administrative Typer CLI (slipbox-cli)
        ├── app.py
        └── commands/        # note.py, vault.py
```

### Key Technical Distinctions

1. **Two-Phase Atomic Writes**: File writes write to a temporary file (`.filename.tmp.PID.UUID`), flush to disk with `os.fsync`, and atomically rename into place. If multiple files are touched during refactoring or folder moves, `MultiFileAtomicContext` tracks touched paths and executes compensating rollbacks if any step fails.
2. **Deterministic Monotonic IDs**: 14-digit numeric IDs (`YYYYMMDDHHMMSS`). Sub-second collisions automatically increment monotonically to guarantee strict uniqueness across the vault.
3. **CommonMark AST Round-Trip**: Employs `markdown-it-py` for parsing frontmatter, headings, prose, and delimited blocks. Surgical body updates rewrite only modified sections while preserving comments and metadata.
4. **Specification & Notification Pattern**: Policy evaluation accumulates all rule violations into structured, actionable diagnostics without throwing premature exceptions.
5. **Strict Relative Paths**: All internal references and SQLite records store vault-relative normalized paths (`folder/filename.md`). Traversal attempts outside the vault are rejected at the domain boundary.

## Vault Layout

```
vault/
├── inbox/                   # Fleeting notes, literature notes, and drafts
│   └── 20260530121554.estado.md
├── notes/                   # Validated permanent atomic notes
│   └── 20260530121554.estado.md
├── archive/                 # Deprecated, inactive, or archived notes
│   └── 20260530121554.estado.md
├── maps/                    # Obsidian JSON Canvas 1.0 visual relationship maps
│   └── teoria-politica.canvas
├── .agents/                 # Provisioned vault-kit rules, skills, workflows, agents, and manifest
└── .slipbox.db              # Ephemeral relational SQLite read model (WAL mode, gitignored)
```

## Strict Business Invariants

- **Fleeting First**: New notes are created strictly in `inbox/`. Creation directly in `notes/` is prohibited.
- **Permanent Promotion Criteria**: A note must pass all blocking rules in `PermanentNotePolicy` before promotion to `notes/`:
  - Exactly 14 numeric digits in `id`, matching the creation `date`.
  - Frontmatter `title` matching H1 without subtitles (`TitleConsistencyRule`).
  - Abstract between 100 and 300 characters (`AbstractLengthRule`).
  - Body prose of at least 1,000 characters (`ERROR` below 1,000; advisory `WARNING` below the 8,000-character depth floor).
  - Zero inline wikilinks (`[[...]]`) or Markdown links (`[text](dest)`) in prose outside code blocks and inline code (`NoInlineLinksInBodyRule`).
  - Backmatter delimiters (`%% link-block`, `%% glossary-block`, `%%`) strictly at column 0 (`ColumnZeroDelimitersRule`).
  - At least 5 unique, non-self wikilinks in `%% link-block` with substantive descriptions and valid file targets.
  - At least 5 unique glossary terms in `%% glossary-block` with non-empty definitions (advisory `WARNING` when missing `—` cognitive peg).
  - All Mermaid node and edge labels enclosed in double quotes (`MermaidQuotedLabelsRule`).
  - At most 4 Obsidian callouts using only `NOTE`, `INFO`, `WARNING`, or `TIP` (`CalloutConstraintsRule`).
  - Zero emojis across metadata, prose, links, and glossary (`NoEmojisRule`).
- **Strict Unarchive Boundary**: Notes unarchived from `archive/` are restored **strictly to `inbox/`** for re-evaluation. They can never jump directly to `notes/`.
- **Granular Updates**: Title changes update frontmatter and H1 without altering the filename slug; slug renames update filename and rewrite all incoming references across the vault.
- **Zero Emojis**: Absolute zero emojis across all code, tests, docstrings, commits, and logs.

## MCP Tool Catalog

### 1. Lifecycle Operations

| Tool               | Description                                                                             |
| :----------------- | :-------------------------------------------------------------------------------------- |
| `create_note`      | Creates a new fleeting note in `inbox/` with an auto-generated monotonic 14-digit ID.   |
| `promote_note`     | Promotes a fleeting note from `inbox/` to `notes/` after full domain policy validation. |
| `promote_notes`    | Batch-promotes multiple notes from `inbox/` to `notes/` in a single call.               |
| `demote_note`      | Demotes a note from `notes/` back to `inbox/` for revisions.                            |
| `archive_note`     | Moves an inactive or deprecated note to `archive/`.                                     |
| `unarchive_note`   | Restores an archived note strictly to `inbox/` for re-evaluation.                       |
| `rename_note_slug` | Renames note filename slug and refactors all incoming wikilinks and canvas references.  |

### 2. Granular Updates

| Tool                 | Description                                                                  |
| :------------------- | :--------------------------------------------------------------------------- |
| `update_title`       | Updates the title in frontmatter and H1 heading without renaming the file.   |
| `update_subtitle`    | Updates or clears the H1 subtitle of a note.                                 |
| `update_abstract`    | Updates the note abstract with strict 100-300 character boundary validation. |
| `update_body`        | Replaces the prose section of a note, preserving H1, links, and glossary.    |
| `append_body`        | Appends text to the end of the note prose section.                           |
| `patch_body_pattern` | Replaces text in the note prose matching a regex pattern or literal string.  |
| `replace_section`    | Replaces only the content under a specific Markdown heading in body prose.   |
| `update_tags`        | Modifies tags using mode `add`, `remove`, or `replace`.                      |
| `update_aliases`     | Modifies aliases using mode `add`, `remove`, or `replace`.                   |

### 3. Block-Level Management

| Tool                   | Description                                                               |
| :--------------------- | :------------------------------------------------------------------------ |
| `add_note_link`        | Adds a structured wikilink connection to a note's Links section.          |
| `add_note_links`       | Batch-adds multiple wikilink connections in one atomic write.             |
| `remove_note_link`     | Removes a wikilink connection from a note's Links section.                |
| `add_glossary_term`    | Adds a conceptual term and definition to a note's Glossary section.       |
| `add_glossary_terms`   | Batch-adds multiple conceptual terms and definitions in one atomic write. |
| `remove_glossary_term` | Removes a conceptual term from a note's Glossary section.                 |

### 4. Inspection & Graph Tracing

| Tool                | Description                                                                                                                      |
| :------------------ | :------------------------------------------------------------------------------------------------------------------------------- |
| `read_note`         | Returns the full parsed contents and structured representation of a note.                                                        |
| `inspect_note`      | Granular structural inspection of note sections (`headings`, `frontmatter`, `abstract`, `body`, `links`, `glossary`, `summary`). |
| `read_canvas`       | Reads an Obsidian JSON Canvas map by slug or filename.                                                                           |
| `trace_connections` | Traces incoming backlinks, outgoing forward links, and canvas references for a note.                                             |

### 5. Auditing & Normalization

| Tool                        | Description                                                                                           |
| :-------------------------- | :---------------------------------------------------------------------------------------------------- |
| `audit_note`                | Audits a note against permanent note policy rules and returns actionable diagnostics.                 |
| `audit_notes`               | Batch-audits multiple notes or an entire folder returning compact diagnostics and depth floor flags.  |
| `audit_frontmatter`         | Audits frontmatter schema, titles, abstract boundaries, and tags.                                     |
| `audit_backmatter`          | Audits links block and glossary block density against quality policies.                               |
| `audit_file_references`     | Detects broken file references across notes in the vault.                                             |
| `normalize_note`            | Standardizes frontmatter, deduplicates tags and aliases, and formats body whitespace.                 |
| `normalize_vault_filenames` | Normalizes non-conforming note filenames to clean kebab-case and updates references across the vault. |

### 6. Vault & Canvas

| Tool                     | Description                                                                              |
| :----------------------- | :--------------------------------------------------------------------------------------- |
| `search_notes`           | Faceted search across notes using SQLite read model with tag, folder, and regex filters. |
| `inspect_vault_health`   | Returns aggregate health metrics of the vault including note counts, links, and orphans. |
| `inspect_vault_taxonomy` | Returns all tags in the vault ordered by frequency of usage.                             |
| `sync_read_model`        | Re-scans filesystem notes and canvases and rebuilds the SQLite read model database.      |
| `create_canvas`          | Creates a new Obsidian JSON Canvas map in `maps/` with nodes and edges.                  |

## MCP Resources

| Resource URI                   | Description                                                                         |
| :----------------------------- | :---------------------------------------------------------------------------------- |
| `slipbox://notes/{identifier}` | Direct read access to full note representation by NoteId, slug, or relative path.   |
| `slipbox://canvases/{name}`    | Direct read access to Obsidian JSON Canvas maps.                                    |
| `slipbox://vault/health`       | Live vault statistics: total notes, breakdown by folder, total links, orphan count. |
| `slipbox://vault/taxonomy`     | Frequency-ordered list of all tags currently in use.                                |

## MCP Prompts

The server also exposes the four packaged `vault-kit/workflows/` guides natively as MCP Prompts alongside concise server `instructions`:

| Prompt Name              | Description                                                                        |
| :----------------------- | :--------------------------------------------------------------------------------- |
| `slipbox_note_authoring` | Atomicity triage, epistemic de-biasing, 4-tier reconnaissance, and note authoring. |
| `slipbox_note_deepening` | Diagnosing and deepening shallow or teleological notes to reference depth.         |
| `slipbox_note_proposal`  | Domain coverage audit, concept graph mapping, and atomic note roadmap proposals.   |
| `slipbox_note_review`    | Batch policy auditing, broken reference detection, and safe batch promotion.       |

## CLI Usage

### Installation

```bash
# Install from PyPI (or with uv tool for an isolated persistent environment)
pip install slipbox-mcp-server
# or: uv tool install slipbox-mcp-server

# Or run directly with uvx
uvx --from slipbox-mcp-server slipbox-mcp --path /path/to/vault
```

### Post-Install Setup (Vault Kit & MCP Client Configuration)

`vault-kit/` is bundled inside the distributed package (`wheel` and `sdist`) and can be provisioned independently for each vault (local scope) and each supported AI client/IDE (global scope: `antigravity`, `claude-desktop`, `claude-code`, `cursor`, `vscode`):

```bash
# 1. Materialize AGENTS.md and .agents/ inside a vault (idempotent, preserves manual edits)
slipbox-cli kit install -p /path/to/vault

# Check installed asset status or preview updates without writing
slipbox-cli kit status -p /path/to/vault
slipbox-cli kit install -p /path/to/vault --dry-run

# 2. Optionally install global skills into a supported client (rules are opt-in via --include-rules)
slipbox-cli kit install --scope global --client antigravity

# 3. Configure the MCP server in your client with a shell-independent launcher (non-destructive merge + timestamped backup)
slipbox-cli mcp clients
slipbox-cli mcp snippet --client vscode -p /path/to/vault
slipbox-cli mcp configure --client antigravity -p /path/to/vault
slipbox-cli mcp configure --client claude-code -p /path/to/second-vault --server-name slipbox-work
```

Set `SLIPBOX_PATH` in your environment to avoid repeating `-p /path/to/vault` on vault commands.

### Running the Server

```bash
# Standard stdio transport for MCP clients (e.g. Claude Desktop, Antigravity)
slipbox-mcp --path /path/to/vault

# SSE network transport
slipbox-mcp --path /path/to/vault --transport sse --host 127.0.0.1 --port 8000
```

### Rebuilding Read Model Index

```bash
slipbox-mcp --path /path/to/vault --sync-db
```

## Vault Kit & Developer Customizations

Agent rules, skills, and workflows are cleanly split by audience:

### Distributable Vault Kit (`vault-kit/`)

Copy into any Slipbox vault (or bundle as an agent plugin):

- [`vault-kit/AGENTS.template.md`](https://github.com/othonhugo/slipbox-mcp/blob/main/vault-kit/AGENTS.template.md): Ready-to-use vault agent protocol with tool precedence, token-efficiency discipline, and full `PermanentNotePolicy` table.
- [`vault-kit/agents/slipbox-architect.md`](https://github.com/othonhugo/slipbox-mcp/blob/main/vault-kit/agents/slipbox-architect.md): Specialist persona for Zettelkasten authoring, deepening, and graph review.
- [`vault-kit/rules/`](https://github.com/othonhugo/slipbox-mcp/tree/main/vault-kit/rules): `slipbox-atomicity.md`, `slipbox-formatting.md`, `slipbox-linking.md`, `slipbox-terminology.md`.
- [`vault-kit/skills/`](https://github.com/othonhugo/slipbox-mcp/tree/main/vault-kit/skills): `slipbox-notes`, `slipbox-mcp`, `slipbox-canvas`.
- [`vault-kit/workflows/`](https://github.com/othonhugo/slipbox-mcp/tree/main/vault-kit/workflows): `slipbox-note-authoring.md`, `slipbox-note-deepening.md`, `slipbox-note-proposal.md`, `slipbox-note-review.md`.

### Repository Engineering Standards (`.agents/`)

Internal rules and skills for developing `slipbox-mcp` itself:

- [`.agents/skills/slipbox-dev/SKILL.md`](https://github.com/othonhugo/slipbox-mcp/blob/main/.agents/skills/slipbox-dev/SKILL.md): Coding standards, Clean Architecture constraints, and verification commands.
- [`.agents/rules/`](https://github.com/othonhugo/slipbox-mcp/tree/main/.agents/rules): `clean-architecture.md`, `domain-modeling.md`, `ast-parser.md`, `tdd-workflow.md`.

## Development & Verification

Common workflows can be run directly via the [`Makefile`](https://github.com/othonhugo/slipbox-mcp/blob/main/Makefile) or standard `uv` commands:

```bash
# Install / update dependencies
make update          # or: uv sync --extra dev

# Run all checks (lint, typecheck, test)
make check

# Run full test suite
make test            # or: uv run python -m pytest tests/ -v

# Check linting and formatting
make lint            # or: uv run isort --check src tests && uv run ruff check src tests

# Auto-format codebase
make format          # or: uv run isort src tests && uv run ruff format src tests

# Run static type checker
make typecheck       # or: uv run mypy src tests
```
