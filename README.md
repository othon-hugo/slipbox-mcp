# Slipbox MCP

Model Context Protocol (MCP) server for granular searching, structured editing, and integrity-preserving note management in digital Zettelkasten knowledge bases.

Built from scratch for version `0.4.0-beta.1` following Clean Architecture (4 layers), Domain-Driven Design (DDD), Specification/Rule Object Pattern for policies, CommonMark AST parsing via `markdown-it-py`, and a decoupled SQLite Read Model (WAL mode) synchronized via Domain Events.

---

## Architectural Principles

The server is organized into four concentric layers following strict Dependency Inversion:

```
src/slipbox/
├── domain/                  # Enterprise business rules & aggregates (zero external deps)
│   ├── models.py            # Note, NoteMetadata, NoteBody, CanvasMap, LinkEntry, GlossaryEntry
│   ├── value_objects.py     # NoteId, Slug, NoteAbstract, TimestampDate, Wikilink, Tag
│   ├── policies.py          # PermanentNotePolicy, FleetingNotePolicy, Rule Objects
│   ├── events.py            # Domain Events for state transitions
│   ├── repositories.py      # Abstract Repository Protocols
│   └── enums.py             # SupportedLanguage, VaultFolder, FolderScope, UpdateModes
├── application/             # Application business rules, Use Cases, and DTOs
│   ├── commands/            # Lifecycle, granular updates, block modifications, canvas
│   ├── queries/             # Inspection, connection tracing, policy auditing
│   ├── services/            # Markdown AST normalization
│   └── dtos.py              # ToolResult, NoteDTO, CreateNoteDTO, ValidationDetails
├── infrastructure/          # External adapters, persistence, and parsers
│   ├── filesystem/          # Two-phase atomic file writes, crash rollback context
│   ├── parser/              # CommonMark AST engine, tokenizer plugins, round-trip serializer
│   ├── database/            # SQLite read model, WAL mode, event projector, query service
│   └── config.py            # Vault directory layout and path resolution
└── interfaces/              # Delivery mechanisms
    ├── mcp/                 # FastMCP server, domain-oriented tool catalog, resources
    └── cli/                 # Command-line interface and sync-db handler
```

### Key Technical Distinctions

1. **Two-Phase Atomic Writes**: File writes write to a temporary file (`.filename.tmp.PID.UUID`), flush to disk with `os.fsync`, and atomically rename into place. If multiple files are touched during refactoring or folder moves, `MultiFileAtomicContext` tracks touched paths and executes compensating rollbacks if any step fails.
2. **Deterministic Monotonic IDs**: 14-digit numeric IDs (`YYYYMMDDHHMMSS`). Sub-second collisions automatically increment monotonically to guarantee strict uniqueness across the vault.
3. **CommonMark AST Round-Trip**: Employs `markdown-it-py` for parsing frontmatter, headings, prose, and delimited blocks. Surgical body updates rewrite only modified sections while preserving comments and metadata.
4. **Specification & Notification Pattern**: Policy evaluation accumulates all rule violations into structured, actionable diagnostics without throwing premature exceptions.
5. **Strict Relative Paths**: All internal references and SQLite records store vault-relative normalized paths (`folder/filename.md`). Traversal attempts outside the vault are rejected at the domain boundary.

---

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
└── .slipbox/                # System metadata and cache (gitignored)
    └── vault.db             # Relational SQLite read model (WAL mode)
```

---

## Strict Business Invariants

- **Fleeting First**: New notes are created strictly in `inbox/`. Creation directly in `notes/` is prohibited.
- **Permanent Promotion Criteria**: A note must pass all rules in `PermanentNotePolicy` before promotion to `notes/`:
  - Exactly 14 numeric digits in `id`, matching the creation `date`.
  - At least 5 wikilinks in the Links block.
  - At least 5 glossary terms in the Glossary block.
  - Abstract between 100 and 300 characters.
  - Body prose of at least 200 characters.
  - No broken internal file references.
- **Strict Unarchive Boundary**: Notes unarchived from `archive/` are restored **strictly to `inbox/`** for re-evaluation. They can never jump directly to `notes/`.
- **Granular Updates**: Title changes update frontmatter and H1 without altering the filename slug; slug renames update filename and rewrite all incoming references across the vault.
- **Zero Emojis**: Absolute zero emojis across all code, tests, docstrings, commits, and logs.

---

## MCP Tool Catalog

### 1. Lifecycle Operations

| Tool               | Description                                                                             |
| :----------------- | :-------------------------------------------------------------------------------------- |
| `create_note`      | Creates a new fleeting note in `inbox/` with an auto-generated monotonic 14-digit ID.   |
| `promote_note`     | Promotes a fleeting note from `inbox/` to `notes/` after full domain policy validation. |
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
| `update_tags`        | Modifies tags using mode `add`, `remove`, or `replace`.                      |
| `update_aliases`     | Modifies aliases using mode `add`, `remove`, or `replace`.                   |

### 3. Block-Level Management

| Tool                   | Description                                                         |
| :--------------------- | :------------------------------------------------------------------ |
| `add_note_link`        | Adds a structured wikilink connection to a note's Links section.    |
| `remove_note_link`     | Removes a wikilink connection from a note's Links section.          |
| `add_glossary_term`    | Adds a conceptual term and definition to a note's Glossary section. |
| `remove_glossary_term` | Removes a conceptual term from a note's Glossary section.           |

### 4. Inspection & Graph Tracing

| Tool                | Description                                                                                                                      |
| :------------------ | :------------------------------------------------------------------------------------------------------------------------------- |
| `read_note`         | Returns the full parsed contents and structured representation of a note.                                                        |
| `inspect_note`      | Granular structural inspection of note sections (`headings`, `frontmatter`, `abstract`, `body`, `links`, `glossary`, `summary`). |
| `read_canvas`       | Reads an Obsidian JSON Canvas map by slug or filename.                                                                           |
| `trace_connections` | Traces incoming backlinks, outgoing forward links, and canvas references for a note.                                             |

### 5. Auditing & Normalization

| Tool                    | Description                                                                           |
| :---------------------- | :------------------------------------------------------------------------------------ |
| `audit_note`            | Audits a note against permanent note policy rules and returns actionable diagnostics. |
| `audit_frontmatter`     | Audits frontmatter schema, titles, abstract boundaries, and tags.                     |
| `audit_backmatter`      | Audits links block and glossary block density against quality policies.               |
| `audit_file_references` | Detects broken file references across notes in the vault.                             |
| `normalize_note`        | Standardizes frontmatter, deduplicates tags and aliases, and formats body whitespace. |

### 6. Vault & Canvas

| Tool                     | Description                                                                              |
| :----------------------- | :--------------------------------------------------------------------------------------- |
| `search_notes`           | Faceted search across notes using SQLite read model with tag, folder, and regex filters. |
| `inspect_vault_health`   | Returns aggregate health metrics of the vault including note counts, links, and orphans. |
| `inspect_vault_taxonomy` | Returns all tags in the vault ordered by frequency of usage.                             |
| `sync_read_model`        | Re-scans filesystem notes and canvases and rebuilds the SQLite read model database.      |
| `create_canvas`          | Creates a new Obsidian JSON Canvas map in `maps/` with nodes and edges.                  |

---

## MCP Resources

| Resource URI                   | Description                                                                         |
| :----------------------------- | :---------------------------------------------------------------------------------- |
| `slipbox://notes/{identifier}` | Direct read access to full note representation by NoteId, slug, or relative path.   |
| `slipbox://canvases/{name}`    | Direct read access to Obsidian JSON Canvas maps.                                    |
| `slipbox://vault/health`       | Live vault statistics: total notes, breakdown by folder, total links, orphan count. |
| `slipbox://vault/taxonomy`     | Frequency-ordered list of all tags currently in use.                                |

---

## CLI Usage

### Running the Server

```bash
# Standard stdio transport for MCP clients (e.g. Claude Desktop, Antigravity)
slipbox-mcp --slipbox-path /path/to/vault

# SSE network transport
slipbox-mcp --slipbox-path /path/to/vault --transport sse --host 127.0.0.1 --port 8000
```

### Rebuilding Read Model Index

```bash
slipbox-mcp --slipbox-path /path/to/vault --sync-db
```

---

## Development & Verification

```bash
# Install dependencies
uv sync --extra dev

# Run full test suite (92 tests)
uv run python -m pytest tests/ -v

# Run linter
uv run python -m ruff check .

# Check formatting
uv run python -m ruff format --check .

# Run static type checker
uv run python -m mypy src tests
```

---

## License

MIT License.
