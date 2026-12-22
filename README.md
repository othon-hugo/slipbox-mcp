<div align="center">

# Slipbox MCP

**Executable domain invariants for Zettelkasten knowledge bases.**  
A Model Context Protocol (MCP) server and administrative CLI for granular search, structured editing, safe refactoring, and one-command client setup.

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![MCP](https://img.shields.io/badge/protocol-MCP-111827?style=flat-square)](https://modelcontextprotocol.io/)
[![License: MIT](https://img.shields.io/badge/license-MIT-10B981?style=flat-square)](https://github.com/othonhugo/slipbox-mcp/blob/main/LICENSE)
[![Tests](https://img.shields.io/badge/tests-184%20passing-16A34A?style=flat-square)](#development--verification)

[Quick Start](#quick-start) · [Why Slipbox MCP?](#why-slipbox-mcp) · [Supported Clients](#supported-clients) · [Tool Catalog](#mcp-tool-catalog) · [Architecture](#architecture) · [Development](#development--verification)

</div>

## Why Slipbox MCP?

Raw file tools let AI agents break wikilinks, ignore formatting rules, and waste tokens rewriting entire Markdown files. **Slipbox MCP replaces prompt reminders with executable invariants:**

| Pillar                          | What you get                                                                                         |
| :------------------------------ | :--------------------------------------------------------------------------------------------------- |
| **Hard gates, not suggestions** | Drafts land in `inbox/`; nothing enters `notes/` until `PermanentNotePolicy` passes.                 |
| **Token-conscious**             | Compact summaries, section-level edits (`inspect_note` + `replace_section`), and batch tools.        |
| **Crash-safe, zero lock-in**    | Plain Markdown via atomic writes (`fsync` + `os.replace`); `.slipbox.db` is rebuildable anytime.     |
| **Ready after install**         | `vault-kit/` ships inside the package — set up vaults and IDEs via `slipbox-cli` with no repo clone. |

## Quick Start

### 1. Install

```bash
# Recommended: isolated persistent install via uv tool
uv tool install slipbox-mcp-server

# Or via pip
pip install slipbox-mcp-server

# Or from source
git clone https://github.com/othonhugo/slipbox-mcp.git
cd slipbox-mcp
uv tool install --editable . --force
```

### 2. Provision your vault (`vault-kit`)

Materialize `AGENTS.md` and `.agents/` (`agents/`, `rules/`, `skills/`, `workflows/`) inside any vault. Re-running is idempotent and preserves manual edits:

```bash
slipbox-cli kit install -p /path/to/vault

# Preview changes without touching disk
slipbox-cli kit install -p /path/to/vault --dry-run

# Inspect drift vs. packaged version
slipbox-cli kit status -p /path/to/vault
```

> Customized files are skipped with a warning by default. Pass `--force` to overwrite after creating a collision-free UTC timestamped backup (`<file>.bak.<YYYYMMDDTHHMMSSZ>`).

### 3. Configure your AI client / IDE

Register the MCP server with a shell-independent launcher (non-destructive JSON merge + timestamped backup):

```bash
# List supported clients and resolved config paths for your OS
slipbox-cli mcp clients

# Preview the exact JSON block without writing
slipbox-cli mcp snippet --client antigravity -p /path/to/vault

# Configure your client safely
slipbox-cli mcp configure --client antigravity -p /path/to/vault

# Register a second vault independently in the same client
slipbox-cli mcp configure --client claude-code -p /path/to/work-vault --server-name slipbox-work
```

Optionally install global skills into a supported client (always-on `rules/` are opt-in via `--include-rules` so non-vault repositories stay untouched):

```bash
slipbox-cli kit install --scope global --client antigravity
```

> Set `SLIPBOX_PATH` in your shell environment to omit `-p /path/to/vault` on vault commands.

## Supported Clients

| Client (`--client`) | Global MCP Config                                  |   Project Scope    | Root Key     | Global Assets (`kit install --scope global`)                          |
| :------------------ | :------------------------------------------------- | :----------------: | :----------- | :-------------------------------------------------------------------- |
| `antigravity`       | `~/.gemini/config/mcp_config.json`                 |         —          | `mcpServers` | `~/.gemini/config/` (`skills`, `agents`, `workflows`; `rules` opt-in) |
| `claude-desktop`    | OS app-support `Claude/claude_desktop_config.json` |         —          | `mcpServers` | Native MCP `instructions` and `@prompt` workflows                     |
| `claude-code`       | `~/.claude.json`                                   |    `.mcp.json`     | `mcpServers` | `~/.claude/` (`skills`, `agents`, `workflows`; `rules` opt-in)        |
| `cursor`            | `~/.cursor/mcp.json`                               | `.cursor/mcp.json` | `mcpServers` | `~/.cursor/` (`skills`; `rules` opt-in)                               |
| `vscode`            | OS user `Code/User/mcp.json`                       | `.vscode/mcp.json` | `servers`    | `~/.copilot/skills/` (GitHub Copilot Agent Skills)                    |

### Launcher Resolution (`--launcher auto|python|binary|uvx`)

- **`auto` (default)**: uses `os.path.abspath(sys.executable)` with `-m slipbox --path <vault>` so GUI IDEs work even without an active shell or `PATH` (preserving virtualenv symlinks for `pyvenv.cfg`). When running from an ephemeral `uvx` cache, it automatically switches to the absolute `uvx` binary path and emits a warning.
- **`--config-path <file>`**: override the target JSON file path for custom setups (for example `~/.copilot/mcp-config.json`).
- **Fail-closed safety**: corrupted JSON configs or manifests abort with an actionable error without modifying the file.

## How It Fits Together

```mermaid
flowchart LR
    Client["AI Client / IDE\n(Antigravity, Claude, Cursor, VS Code)"] -->|"stdio / SSE / HTTP"| MCP["slipbox-mcp\nTools + Resources + Prompts"]
    CLI["slipbox-cli\nkit / mcp / vault / note"] --> Kit["Bundled vault-kit/\nAGENTS.md + .agents/"]
    CLI --> Config["Client JSON Config\n(non-destructive merge + .bak)"]
    MCP --> App["Application Layer\nUse Cases & Policies"]
    App --> FS["Vault Markdown Files\n(source of truth, atomic writes)"]
    App --> DB[".slipbox.db\n(ephemeral SQLite WAL read model)"]
```

### Vault Layout

```text
vault/
├── inbox/                   # Fleeting notes, literature notes, and drafts
│   └── 20260530121554.estado.md
├── notes/                   # Validated permanent atomic notes
├── archive/                 # Deprecated or inactive notes (restore strictly to inbox/)
├── maps/                    # Obsidian JSON Canvas 1.0 visual relationship maps
├── .agents/                 # Provisioned vault-kit (rules, skills, workflows, agents, manifest)
├── AGENTS.md                # Vault agent protocol (from AGENTS.template.md)
└── .slipbox.db              # Ephemeral SQLite read model (WAL mode, gitignored)
```

## Strict Business Invariants

- **Fleeting First**: New notes are created strictly in `inbox/`. Direct creation in `notes/` is prohibited.
- **Strict Unarchive Boundary**: Restoring from `archive/` sends notes **strictly to `inbox/`** for re-evaluation.
- **Permanent Promotion Gate (`PermanentNotePolicy`)**:
  - 14-digit monotonic `id` (`YYYYMMDDHHMMSS`) matching `date`.
  - Frontmatter `title` matching H1 without subtitles (`TitleConsistencyRule`).
  - `abstract` strictly between 100 and 300 characters (`AbstractLengthRule`).
  - Body prose >= 1,000 characters (`ERROR` below 1,000; advisory `WARNING` below 8,000).
  - Zero inline wikilinks (`[[...]]`) or Markdown links (`[text](dest)`) in prose outside code blocks/inline code (`NoInlineLinksInBodyRule`).
  - Backmatter delimiters (`%% link-block`, `%% glossary-block`, `%%`) strictly at column 0 (`ColumnZeroDelimitersRule`).
  - > = 5 unique, non-self wikilinks in `%% link-block` with substantive descriptions and valid targets.
  - > = 5 unique glossary terms in `%% glossary-block` with non-empty definitions (advisory `WARNING` when missing `—` cognitive peg).
  - All Mermaid node and edge labels double-quoted (`MermaidQuotedLabelsRule`).
  - At most 4 Obsidian callouts using only `NOTE`, `INFO`, `WARNING`, or `TIP` (`CalloutConstraintsRule`).
  - Zero emojis across code, metadata, prose, backmatter, canvases, logs, and commits (`NoEmojisRule`).

## MCP Tool Catalog

<details>
<summary><strong>1. Lifecycle Operations</strong> (7 tools)</summary>

| Tool               | Description                                                                           |
| :----------------- | :------------------------------------------------------------------------------------ |
| `create_note`      | Creates a new fleeting note in `inbox/` with an auto-generated monotonic 14-digit ID. |
| `promote_note`     | Promotes a fleeting note from `inbox/` to `notes/` after full policy validation.      |
| `promote_notes`    | Batch-promotes multiple notes from `inbox/` to `notes/` in a single call.             |
| `demote_note`      | Demotes a note from `notes/` back to `inbox/` for revisions.                          |
| `archive_note`     | Moves an inactive or deprecated note to `archive/`.                                   |
| `unarchive_note`   | Restores an archived note strictly to `inbox/` for re-evaluation.                     |
| `rename_note_slug` | Renames filename slug and refactors all incoming wikilinks and canvas references.     |

</details>

<details>
<summary><strong>2. Granular Updates</strong> (9 tools)</summary>

| Tool                 | Description                                                         |
| :------------------- | :------------------------------------------------------------------ |
| `update_title`       | Updates title in frontmatter and H1 without renaming the file.      |
| `update_subtitle`    | Updates or clears the H1 subtitle of a note.                        |
| `update_abstract`    | Updates abstract with strict 100-300 character boundary validation. |
| `update_body`        | Replaces prose section, preserving H1, links, and glossary.         |
| `append_body`        | Appends text to the end of the prose section.                       |
| `patch_body_pattern` | Replaces text in prose matching a regex pattern or literal string.  |
| `replace_section`    | Replaces only the content under a specific Markdown heading.        |
| `update_tags`        | Modifies tags using mode `add`, `remove`, or `replace`.             |
| `update_aliases`     | Modifies aliases using mode `add`, `remove`, or `replace`.          |

</details>

<details>
<summary><strong>3. Block-Level Management</strong> (6 tools)</summary>

| Tool                   | Description                                                   |
| :--------------------- | :------------------------------------------------------------ |
| `add_note_link`        | Adds a structured wikilink connection to `%% link-block`.     |
| `add_note_links`       | Batch-adds multiple wikilink connections in one atomic write. |
| `remove_note_link`     | Removes a wikilink connection from `%% link-block`.           |
| `add_glossary_term`    | Adds a conceptual term and definition to `%% glossary-block`. |
| `add_glossary_terms`   | Batch-adds multiple glossary terms in one atomic write.       |
| `remove_glossary_term` | Removes a conceptual term from `%% glossary-block`.           |

</details>

<details>
<summary><strong>4. Inspection & Graph Tracing</strong> (4 tools)</summary>

| Tool                | Description                                                                                                      |
| :------------------ | :--------------------------------------------------------------------------------------------------------------- |
| `read_note`         | Returns the full parsed contents and structured representation of a note.                                        |
| `inspect_note`      | Granular inspection of sections (`headings`, `frontmatter`, `abstract`, `body`, `links`, `glossary`, `summary`). |
| `read_canvas`       | Reads an Obsidian JSON Canvas map by slug or filename.                                                           |
| `trace_connections` | Traces incoming backlinks, outgoing links, and canvas references.                                                |

</details>

<details>
<summary><strong>5. Auditing & Normalization</strong> (7 tools)</summary>

| Tool                        | Description                                                                      |
| :-------------------------- | :------------------------------------------------------------------------------- |
| `audit_note`                | Audits a note against `PermanentNotePolicy` and returns actionable diagnostics.  |
| `audit_notes`               | Batch-audits notes or an entire folder with compact diagnostics and depth flags. |
| `audit_frontmatter`         | Audits frontmatter schema, titles, abstract boundaries, and tags.                |
| `audit_backmatter`          | Audits link and glossary block density against quality policies.                 |
| `audit_file_references`     | Detects broken file references across notes in the vault.                        |
| `normalize_note`            | Standardizes frontmatter, deduplicates tags/aliases, and formats whitespace.     |
| `normalize_vault_filenames` | Normalizes non-conforming filenames to kebab-case and updates references.        |

</details>

<details>
<summary><strong>6. Vault & Canvas</strong> (5 tools)</summary>

| Tool                     | Description                                                               |
| :----------------------- | :------------------------------------------------------------------------ |
| `search_notes`           | Faceted search via SQLite read model with tag, folder, and regex filters. |
| `inspect_vault_health`   | Returns aggregate vault metrics including counts, links, and orphans.     |
| `inspect_vault_taxonomy` | Returns all tags ordered by frequency of usage.                           |
| `sync_read_model`        | Re-scans Markdown notes and canvases to rebuild `.slipbox.db`.            |
| `create_canvas`          | Creates a new Obsidian JSON Canvas map in `maps/` with nodes and edges.   |

</details>

## MCP Resources & Prompts

### Resources

| URI                            | Description                                                 |
| :----------------------------- | :---------------------------------------------------------- |
| `slipbox://notes/{identifier}` | Full note representation by NoteId, slug, or relative path. |
| `slipbox://canvases/{name}`    | Obsidian JSON Canvas map data.                              |
| `slipbox://vault/health`       | Live vault counts, links, and orphan metrics.               |
| `slipbox://vault/taxonomy`     | Frequency-ordered list of all tags in use.                  |

### Native Prompts & Server Instructions

The server ships concise `instructions` on `MCPServer` and exposes all four packaged `vault_kit/workflows/` guides as native MCP Prompts:

| Prompt                   | Purpose                                                                            |
| :----------------------- | :--------------------------------------------------------------------------------- |
| `slipbox_note_authoring` | Atomicity triage, epistemic de-biasing, 4-tier reconnaissance, and note authoring. |
| `slipbox_note_deepening` | Diagnosing shallow or teleological notes and deepening them to reference depth.    |
| `slipbox_note_proposal`  | Domain coverage audit, concept graph mapping, and atomic roadmap proposals.        |
| `slipbox_note_review`    | Batch policy auditing, broken reference checks, and safe batch promotion.          |

## Running the Server Directly

```bash
# Standard stdio transport (default for MCP clients)
slipbox-mcp --path /path/to/vault

# SSE network transport
slipbox-mcp --path /path/to/vault --transport sse --host 127.0.0.1 --port 8000

# Rebuild SQLite read model without starting the server
slipbox-mcp --path /path/to/vault --sync-db
```

## Architecture

Built with four concentric Clean Architecture layers following strict Dependency Inversion:

<details>
<summary><strong>View package layout</strong></summary>

```text
src/slipbox/
├── domain/                  # Pure business rules & aggregates (zero I/O)
│   ├── models.py            # Note, NoteMetadata, NoteBody, CanvasMap, LinkEntry, GlossaryEntry
│   ├── value_objects.py     # NoteId, Slug, NoteAbstract, TimestampDate, Wikilink, Tag
│   ├── markdown_sections.py # Pure heading/section extraction and replacement
│   ├── policies/            # Rule Objects & Composite Policies (PermanentNotePolicy, FleetingNotePolicy)
│   ├── events.py            # Domain Events for state transitions
│   ├── repositories.py      # Abstract Repository Protocols
│   └── enums.py             # SupportedLanguage, VaultFolder, FolderScope, UpdateModes
├── application/             # Use Cases, Application Services, and DTOs
│   ├── commands/            # Lifecycle, granular/section updates, single & batch blocks, canvas
│   ├── queries/             # Inspection, connection tracing, single & batch policy auditing
│   ├── services/            # kit_provisioning, mcp_config, normalization, sync
│   └── dtos.py              # ToolResult, NoteDTO, NoteMutationSummaryDTO, CreateNoteDTO
├── infrastructure/          # External adapters, persistence, and parsers
│   ├── assets/              # Packaged vault-kit loader (importlib.resources)
│   ├── _assets/vault_kit/   # Distributable agent rules, skills, workflows, templates
│   ├── clients/             # Multi-platform MCP client registry (5 IDEs/clients)
│   ├── filesystem/          # Two-phase atomic writes, collision-free backups, rollback context
│   ├── parser/              # CommonMark AST engine (markdown-it-py), round-trip serializer
│   ├── database/            # SQLite read model (WAL mode), event projector, query service
│   └── config.py            # Vault paths and SLIPBOX_PATH resolution
└── interfaces/              # Delivery mechanisms
    ├── mcp/                 # MCPServer, prompts, entrypoint (slipbox-mcp), tool catalog, resources
    └── cli/                 # Typer CLI (slipbox-cli) with lazy context: kit, mcp, note, vault
```

</details>

### Key Assets

- **Distributable Vault Kit (`src/slipbox/_assets/vault_kit/`)**: [`AGENTS.template.md`](https://github.com/othonhugo/slipbox-mcp/blob/main/src/slipbox/_assets/vault_kit/AGENTS.template.md), [`agents/slipbox-architect.md`](https://github.com/othonhugo/slipbox-mcp/blob/main/src/slipbox/_assets/vault_kit/agents/slipbox-architect.md), [`rules/`](https://github.com/othonhugo/slipbox-mcp/tree/main/src/slipbox/_assets/vault_kit/rules), [`skills/`](https://github.com/othonhugo/slipbox-mcp/tree/main/src/slipbox/_assets/vault_kit/skills) (`slipbox-notes`, `slipbox-mcp`, `slipbox-canvas`), and [`workflows/`](https://github.com/othonhugo/slipbox-mcp/tree/main/src/slipbox/_assets/vault_kit/workflows).
- **Engineering Standards (`.agents/`)**: [`.agents/skills/slipbox-dev/SKILL.md`](https://github.com/othonhugo/slipbox-mcp/blob/main/.agents/skills/slipbox-dev/SKILL.md) and [`.agents/rules/`](https://github.com/othonhugo/slipbox-mcp/tree/main/.agents/rules).

## Development & Verification

Use the [`Makefile`](https://github.com/othonhugo/slipbox-mcp/blob/main/Makefile) or `uv` directly:

```bash
make update     # uv sync --extra dev
make check      # isort --check, ruff check, mypy src tests, pytest
make format     # isort + ruff format
make test       # uv run python -m pytest tests/ -v
make lint       # uv run isort --check src tests && uv run ruff check src tests
make typecheck  # uv run mypy src tests
```

<div align="center">

MIT License · Made for people who want their AI agent to respect their Zettelkasten.

</div>
