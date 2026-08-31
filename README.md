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
│       ├── cli.py           # Command-line interface and argument parser
│       ├── config.py        # Vault path discovery and environment settings
│       ├── models.py        # Pydantic schemas for notes, search, and stats
│       ├── parser.py        # YAML frontmatter, wikilinks, and block parser
│       ├── search.py        # Granular search engine with graph traversal
│       ├── server.py        # FastMCP server exposing tools and resources
│       ├── validator.py     # Slug generation, timestamp ID, and integrity rules
│       └── vault.py         # File operations and repository layer
└── tests/
    ├── __init__.py
    ├── conftest.py          # Pytest fixtures and mock vault setup
    ├── test_parser.py       # Parser and serializer test cases
    ├── test_search.py       # Search filters, regex, and graph tests
    ├── test_server.py       # MCP tool and resource integration tests
    ├── test_validator.py    # Frontmatter and slug validation tests
    └── test_vault.py        # Vault CRUD and promotion tests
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
| `lang`           | `string`        | `null`  | Filter by language code (e.g. `"pt"`, `"en"`).                                              |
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

Create a new note adhering to Zettelkasten rules and standardized filenames.

| Parameter        | Type            | Default      | Description                                               |
| :--------------- | :-------------- | :----------- | :-------------------------------------------------------- |
| `title`          | `string`        | _(Required)_ | Short title of the concept.                               |
| `subtitle`       | `string`        | `null`       | Subtitle for the `# Title: Subtitle` heading.             |
| `body`           | `string`        | `""`         | Main body text.                                           |
| `folder`         | `string`        | `"inbox"`    | Target folder (`"inbox"` or `"notes"`).                   |
| `lang`           | `string`        | `"pt"`       | Language code.                                            |
| `tags`           | `array[string]` | `[]`         | List of taxonomic tags.                                   |
| `alias`          | `array[string]` | `[]`         | Alternative names.                                        |
| `link_block`     | `array[string]` | `null`       | Connected concepts (`[[wikilinks]]` with explanation).    |
| `glossary_block` | `array[string]` | `null`       | Glossary terms with definitions and memory hooks.         |
| `id`             | `string`        | `null`       | Custom 14-digit timestamp ID (auto-generated if omitted). |
| `slug`           | `string`        | `null`       | Custom slug (auto-generated in kebab-case if omitted).    |
| `overwrite`      | `boolean`       | `false`      | Allow overwriting existing file if identical.             |

### `update_note`

Update an existing note while preserving frontmatter, structure, and delimiter blocks.

| Parameter         | Type            | Description                            |
| :---------------- | :-------------- | :------------------------------------- |
| `note_id_or_path` | `string`        | Target note identifier or path.        |
| `title`           | `string`        | Updated title.                         |
| `subtitle`        | `string`        | Updated subtitle.                      |
| `body`            | `string`        | Replaces body content.                 |
| `append_body`     | `string`        | Appends new paragraphs to the body.    |
| `tags`            | `array[string]` | Replaces tags list.                    |
| `append_tags`     | `array[string]` | Adds new tags to existing tags.        |
| `alias`           | `array[string]` | Replaces aliases.                      |
| `lang`            | `string`        | Updated language code.                 |
| `link_block`      | `array[string]` | Replaces link-block contents.          |
| `append_links`    | `array[string]` | Appends new links to link-block.       |
| `glossary_block`  | `array[string]` | Replaces glossary-block contents.      |
| `append_glossary` | `array[string]` | Appends new entries to glossary-block. |

### `promote_note`

Promotes a note from `inbox/` to `notes/`, standardizing filename and validating permanent note integrity.

| Parameter         | Type      | Default      | Description                                          |
| :---------------- | :-------- | :----------- | :--------------------------------------------------- |
| `note_id_or_path` | `string`  | _(Required)_ | Note identifier or relative path in `inbox/`.        |
| `overwrite`       | `boolean` | `false`      | Allow overwriting in `notes/` if destination exists. |

### `list_tags`

Lists all unique tags in the vault ordered by frequency of occurrence.

### `get_vault_stats`

Returns aggregate statistics: note counts per folder, unique tag counts, language distribution, average character count, and orphan count.

## MCP Resources

The server registers direct resource URIs for reading notes:

- `slipbox://notes/{note_id}`: Direct access to Markdown content for notes in `notes/`.
- `slipbox://inbox/{note_id}`: Direct access to Markdown content for notes in `inbox/`.
