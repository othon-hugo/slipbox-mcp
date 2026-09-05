# Slipbox MCP Server

A Model Context Protocol (MCP) server written in Python for granular searching and integrity-preserving creation, updating, and promotion of Zettelkasten notes in Slipbox knowledge bases.

## Overview

The Slipbox MCP server enables AI assistants and agents (such as Antigravity, Claude Desktop, Cursor, and Zed) to interact directly with your Slipbox knowledge graph. It provides:

- **Granular Search**: Query by full-text, regular expressions, metadata tags (AND/OR logic), language codes, date ranges, specific markdown blocks (`link-block`, `glossary-block`, or body only), and graph connections (backlinks, forward links, and orphan notes).
- **Integrity-Preserving Creation**: Generates unique timestamp IDs (`YYYYMMDDHHMMSS`), standardizes filenames (`<id>.<slug>.md`), enforces YAML frontmatter formatting, and generates structural Zettelkasten blocks (`link-block` and `glossary-block`).
- **Atomic Modification & Promotion**: Edit notes, append body paragraphs, merge tags, and promote drafted notes from `inbox/` to permanent storage in `notes/` with structural validation.
- **Taxonomy & Graph Insights**: Inspect vault metrics, language distribution, and tag frequencies across the knowledge base.

## Repository Structure

```text
.src/
├── pyproject.toml           # Build configuration and dependencies
├── README.md                # Server documentation and configuration guide
├── .gitignore               # Python and environment ignore rules
├── src/
│   └── slipbox_mcp/
│       ├── __init__.py      # Package initialization
│       ├── __main__.py      # Module execution entrypoint
│       ├── blocks.py        # Delimited %% block manipulation and bullet parsing
│       ├── cli.py           # Command-line interface and argument parser
│       ├── config.py        # Vault path discovery and environment settings
│       ├── database.py      # SQLite persistence, WAL mode, relational schema
│       ├── exceptions.py    # Domain error hierarchy
│       ├── fs.py            # Atomic writes and blast-radius path containment
│       ├── models.py        # Pydantic schemas for notes, search, and stats
│       ├── parser.py        # YAML frontmatter, wikilinks, and block parser
│       ├── search.py        # Granular search engine with graph traversal
│       ├── server.py        # FastMCP server exposing tools and resources
│       ├── validator.py     # Slug generation, timestamp ID, and integrity rules
│       └── vault.py         # File operations and repository layer
└── tests/
    ├── __init__.py
    ├── conftest.py          # Pytest fixtures and mock vault setup
    ├── test_blocks.py       # Block extraction and insertion tests
    ├── test_database.py     # SQLite persistence, schema, and cascades tests
    ├── test_fs.py           # Atomic writes, path safety, and rollback tests
    ├── test_parser.py       # Parser and serializer test cases
    ├── test_search.py       # Search filters, regex, and graph tests
    ├── test_server.py       # MCP tool and resource integration tests
    ├── test_validator.py    # Frontmatter and slug validation tests
    └── test_vault.py        # Vault CRUD and SQLite synchronization tests
```

## Prerequisites & Installation

The server requires **Python >= 3.11** and is optimized for use with [`uv`](https://github.com/astral-sh/uv).

### 1. Installation via `uv`

```bash
# Clone or navigate to the .src directory
cd /path/to/slipbox/.src

# Create virtual environment and install dependencies
uv venv
uv pip install -e .
```

### 2. Running Tests

```bash
uv run pytest -v
```

## Running the Server

### Command Line Interface (CLI)

```bash
# Standard stdio mode (used by MCP clients)
uv run slipbox-mcp --slipbox-path /path/to/slipbox

# Synchronize the SQLite database index (vault/vault.db) with the filesystem
uv run slipbox-mcp --slipbox-path /path/to/slipbox --sync-db

# SSE transport mode (optional, for web clients)
uv run slipbox-mcp --slipbox-path /path/to/slipbox --transport sse --port 8000
```

### Environment Variables

- `SLIPBOX_PATH`: Path to the root directory of your Slipbox (containing `inbox/`, `notes/`, `maps/`, etc.). If omitted, the server automatically checks the current working directory and parent directory.

## MCP Client Configuration

### 1. Antigravity IDE (`mcp_config.json`)

Add the following to your `mcp_config.json` in your Antigravity configuration or workspace:

```json
{
  "mcpServers": {
    "slipbox": {
      "command": "uv",
      "args": [
        "--directory",
        "/home/dev/workspaces/github.com/othonhugo/slipbox/.src",
        "run",
        "slipbox-mcp",
        "--slipbox-path",
        "/home/dev/workspaces/github.com/othonhugo/slipbox"
      ]
    }
  }
}
```

### 2. Claude Desktop (`claude_desktop_config.json`)

Add the server entry to your Claude Desktop configuration:

```json
{
  "mcpServers": {
    "slipbox": {
      "command": "uv",
      "args": [
        "--directory",
        "/absolute/path/to/slipbox/.src",
        "run",
        "slipbox-mcp",
        "--slipbox-path",
        "/absolute/path/to/slipbox"
      ]
    }
  }
}
```

### 3. Cursor IDE

In Cursor Settings > Features > MCP:

- **Name**: `slipbox`
- **Type**: `command`
- **Command**: `uv --directory /absolute/path/to/slipbox/.src run slipbox-mcp --slipbox-path /absolute/path/to/slipbox`

## Available MCP Tools

### `search_notes`

Granular search across notes with text matching, metadata filters, block targeting, and graph relations.

| Parameter        | Type            | Default | Description                                                                                 |
| :--------------- | :-------------- | :------ | :------------------------------------------------------------------------------------------ |
| `query`          | `string`        | `null`  | Full-text query or regex pattern.                                                           |
| `is_regex`       | `boolean`       | `false` | Treat `query` as a regular expression.                                                      |
| `folder`         | `string`        | `"all"` | Target directory (`"inbox"`, `"notes"`, `"maps"`, `"all"`).                                 |
| `language`       | `string`        | `null`  | Filter by language code (e.g. `"pt"`, `"en"`).                                              |
| `tags`           | `array[string]` | `null`  | List of tags to filter by.                                                                  |
| `tag_match_mode` | `string`        | `"any"` | `"any"` (OR condition) or `"all"` (AND condition).                                          |
| `date_from`      | `string`        | `null`  | Filter notes on or after timestamp (`YYYY-MM-DD` or `YYYYMMDDHHMMSS`).                      |
| `date_to`        | `string`        | `null`  | Filter notes on or before timestamp.                                                        |
| `block_target`   | `string`        | `"all"` | Restrict search to `"all"`, `"body_only"`, `"link_block_only"`, or `"glossary_block_only"`. |
| `links_to`       | `string`        | `null`  | Backlink lookup: notes referencing this ID or title.                                        |
| `links_from`     | `string`        | `null`  | Forward link lookup: notes referenced by this note ID.                                      |
| `orphans_only`   | `boolean`       | `false` | Filter notes with zero incoming and outgoing links.                                         |
| `limit`          | `integer`       | `50`    | Maximum results to return (1-500).                                                          |
| `offset`         | `integer`       | `0`     | Pagination offset.                                                                          |

### `get_note`

Fetch complete note details, structured frontmatter, parsed blocks, and raw content.

| Parameter    | Type     | Description                                                  |
| :----------- | :------- | :----------------------------------------------------------- |
| `identifier` | `string` | Timestamp ID (`AAAAMMDDHHMMSS`), filename, or relative path. |

### `create_note`

Create a new note strictly inside `inbox/` adhering to Zettelkasten rules and standardized filenames.

| Parameter        | Type            | Default      | Description                                             |
| :--------------- | :-------------- | :----------- | :------------------------------------------------------ |
| `title`          | `string`        | _(Required)_ | Short title of the concept for frontmatter and H1.      |
| `subtitle`       | `string`        | `null`       | Optional subtitle for the `# Title: Subtitle` heading.  |
| `body`           | `string`        | `""`         | Main body text.                                         |
| `language`       | `string`        | `"pt"`       | Language code (e.g. `"pt"`, `"en"`).                    |
| `tags`           | `array[string]` | `[]`         | List of taxonomic tags.                                 |
| `alias`          | `array[string]` | `[]`         | Alternative names or cross-lingual aliases.             |
| `link_block`     | `object`        | `null`       | Connected concepts (mapping of target to description).  |
| `glossary_block` | `object`        | `null`       | Vocabulary definitions (mapping of term to definition). |

### `link_notes`

Connect two notes or link a concept placeholder in backmatter blocks (`link-block` or `glossary-block`) with optional bidirectional updates.

| Parameter           | Type      | Default        | Description                                               |
| :------------------ | :-------- | :------------- | :-------------------------------------------------------- |
| `source_id_or_path` | `string`  | _(Required)_   | Source note identifier or relative path.                  |
| `target_slug_or_id` | `string`  | _(Required)_   | Target note identifier, filename, or concept placeholder. |
| `description`       | `string`  | _(Required)_   | Context or nature of the connection.                      |
| `bidirectional`     | `boolean` | `false`        | If `true`, also inserts a reverse link in target note.    |
| `block_type`        | `string`  | `"link-block"` | Target block (`"link-block"` or `"glossary-block"`).      |

### `unlink_notes`

Remove a link to a target note or concept placeholder from a note's backmatter block.

| Parameter           | Type      | Default        | Description                                               |
| :------------------ | :-------- | :------------- | :-------------------------------------------------------- |
| `source_id_or_path` | `string`  | _(Required)_   | Source note identifier or relative path.                  |
| `target_slug_or_id` | `string`  | _(Required)_   | Target note identifier, filename, or concept placeholder. |
| `bidirectional`     | `boolean` | `false`        | If `true`, also removes reverse link in target note.      |
| `block_type`        | `string`  | `"link-block"` | Target block (`"link-block"` or `"glossary-block"`).      |

### `promote_note`

Promotes a drafted note from `inbox/` to `notes/`, standardizing filename and validating permanent note integrity.

| Parameter         | Type     | Default      | Description                                   |
| :---------------- | :------- | :----------- | :-------------------------------------------- |
| `note_id_or_path` | `string` | _(Required)_ | Note identifier or relative path in `inbox/`. |

### `demote_note`

Moves a note from `notes/` back to `inbox/`, standardizing filename and returning it to draft status.

| Parameter         | Type     | Default      | Description                                   |
| :---------------- | :------- | :----------- | :-------------------------------------------- |
| `note_id_or_path` | `string` | _(Required)_ | Note identifier or relative path in `notes/`. |

### `archive_note`

Moves a note from `notes/` or `inbox/` into the `archive/` directory, preserving historical records.

| Parameter         | Type     | Default      | Description                                  |
| :---------------- | :------- | :----------- | :------------------------------------------- |
| `note_id_or_path` | `string` | _(Required)_ | Note identifier, filename, or relative path. |

### `unarchive_note`

Restores an archived note back to `inbox/` or `notes/`. When restored to `notes/`, permanent Zettelkasten criteria are strictly validated.

| Parameter         | Type     | Default      | Description                                                |
| :---------------- | :------- | :----------- | :--------------------------------------------------------- |
| `note_id_or_path` | `string` | _(Required)_ | Note identifier, filename, or relative path in `archive/`. |
| `destination`     | `string` | `"inbox"`    | Destination directory (`"inbox"` or `"notes"`).            |

### `rename_note`

Renames a note's title and slug while preserving its immutable 14-digit timestamp ID. Optionally refactors all referencing wikilinks in markdown files and canvas maps with atomic rollback protection.

| Parameter           | Type      | Default      | Description                                               |
| :------------------ | :-------- | :----------- | :-------------------------------------------------------- |
| `note_id_or_path`   | `string`  | _(Required)_ | Note identifier, filename, or relative path.              |
| `new_title`         | `string`  | _(Required)_ | New title for frontmatter and H1 header.                  |
| `new_slug`          | `string`  | `null`       | Optional custom slug (defaults to slugified `new_title`). |
| `update_references` | `boolean` | `true`       | If `true`, refactors wikilinks across vault notes/maps.   |

### `lint_note`

Audits a note or the entire vault against Zettelkasten integrity rules (frontmatter, ID-date consistency, filename pattern, markdown syntax, link block count >= 5, glossary items >= 5).

| Parameter    | Type      | Default | Description                                                    |
| :----------- | :-------- | :------ | :------------------------------------------------------------- |
| `identifier` | `string`  | `""`    | Note identifier or filename to inspect.                        |
| `all_notes`  | `boolean` | `false` | When `true`, runs lint audit across all notes in vault/folder. |
| `folder`     | `string`  | `"all"` | Target directory (`"inbox"`, `"notes"`, `"archive"`, `"all"`). |

### `get_backlinks`

Retrieves all incoming links referencing a note.

| Parameter         | Type     | Default      | Description                                |
| :---------------- | :------- | :----------- | :----------------------------------------- |
| `note_id_or_path` | `string` | _(Required)_ | Target note identifier, filename, or path. |

### `get_outgoing_links`

Retrieves all outgoing connections and concept placeholders from a note.

| Parameter         | Type     | Default      | Description                                |
| :---------------- | :------- | :----------- | :----------------------------------------- |
| `note_id_or_path` | `string` | _(Required)_ | Source note identifier, filename, or path. |

### `create_canvas`

Create an Obsidian JSON Canvas 1.0 visual map inside `maps/`.

| Parameter  | Type            | Default      | Description                                           |
| :--------- | :-------------- | :----------- | :---------------------------------------------------- |
| `title`    | `string`        | _(Required)_ | Canvas title used for filename and header.            |
| `nodes`    | `array[object]` | `[]`         | List of JSON Canvas 1.0 nodes (`text`, `file`, etc.). |
| `edges`    | `array[object]` | `[]`         | List of JSON Canvas 1.0 directed edges.               |
| `language` | `string`        | `"pt"`       | Language code.                                        |
| `tags`     | `array[string]` | `[]`         | Taxonomic tags.                                       |

### `list_tags`

Lists all unique tags in the vault ordered by frequency of occurrence.

### `get_vault_stats`

Returns aggregate statistics: note counts per folder, unique tag counts, language distribution, average character count, and orphan count.

## MCP Resources

The server registers direct resource URIs for reading notes and canvas visual maps:

- `slipbox://notes/{note_id}`: Direct access to Markdown content for notes in `notes/`.
- `slipbox://inbox/{note_id}`: Direct access to Markdown content for notes in `inbox/`.
- `slipbox://archive/{note_id}`: Direct access to Markdown content for notes in `archive/`.
- `slipbox://canvas/{canvas_id}`: Direct access to JSON Canvas 1.0 content for maps in `maps/`.

## SQLite Database Index

The vault maintains an SQLite database index located at `<vault_root>/vault/vault.db`:

- **WAL Mode & Foreign Keys**: Configured with Write-Ahead Logging (`PRAGMA journal_mode = WAL;`) and cascading foreign keys for high-performance concurrent access.
- **Strict Relative Paths**: In adherence to vault portability, all paths stored in SQLite (`relative_path`, `file_ref`) are strictly validated and formatted relative to the vault root.
- **Relational Tables**:
  - `notes`: Metadata, modification timestamps (`file_mtime_ns`), word counts, preview text.
  - `note_tags`: Normalized tags for fast taxonomic indexing.
  - `note_aliases`: Alternate titles and multi-language aliases.
  - `note_links`: Delimited block links and inline wikilinks with resolved targets.
  - `canvases` & `canvas_nodes`: Obsidian Canvas structures and node references.
- **Automatic Sync**: Synchronized during `create_note`, `link_notes`, `unlink_notes`, `promote_note`, `demote_note`, `create_canvas`, and on startup via `sync_index`. It can also be rebuilt or validated via CLI with `--sync-db`.
