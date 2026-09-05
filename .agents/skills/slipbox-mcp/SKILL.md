---
name: slipbox-mcp
description: Use when managing, searching, creating, linking, unlinking, promoting, archiving, unarchiving, renaming, or linting Zettelkasten knowledge notes, wikilinks, backlinks, tags, canvases, and slipbox vaults via the slipbox MCP tools.
---

# Slipbox MCP Skill

## Overview

The `slipbox-mcp` skill guides the agent in managing a digital Zettelkasten / Slipbox knowledge base using structured MCP tools. It enforces atomic note principles, standard timestamp identification (`YYYYMMDDHHMMSS`), YAML frontmatter integrity, delimited metadata blocks, bidirectional wikilinking, Obsidian Canvas generation, permanent note linting, archive management, and safe reference-preserving renaming.

---

## When to Use

Use this skill when:

- Creating fleeting or literature notes strictly in `inbox/`.
- Promoting validated, permanent atomic notes to `notes/` (requiring 5+ links and 5+ glossary items).
- Archiving notes to `archive/` or restoring them with `unarchive_note`.
- Renaming notes safely while updating all wikilink references in markdown files and canvas maps.
- Auditing notes and vault integrity with `lint_note`.
- Inspecting incoming links (`get_backlinks`) or outgoing links (`get_outgoing_links`).
- Creating Obsidian Canvas maps in `maps/`.
- Connecting or disconnecting notes with `link_notes` or `unlink_notes`.
- Searching for concepts, tags, backlinks (`links_to`), forward links (`links_from`), or unconnected notes (`orphans_only`).
- Inspecting taxonomy (`list_tags`) or vault health metrics (`get_vault_stats`).

Do **NOT** use this skill for:

- Generic project file editing outside the Slipbox vault folders (`inbox/`, `notes/`, `archive/`, `maps/`).
- Managing non-markdown binary assets directly (use standard filesystem tools).
- Directly modifying or querying the internal SQLite index (`vault/vault.db`) with text tools. The database is synchronized automatically by the MCP server (or via CLI `--sync-db`).

---

## MCP Tools Quick Reference

| Tool                 | Purpose                                                                                | Key Arguments                                                                                                     |
| :------------------- | :------------------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------- |
| `search_notes`       | Filter notes by text, regex, tag, language, links, or orphan status                    | `query`, `tags`, `tag_match_mode`, `language`, `links_to`, `links_from`, `orphans_only`, `folder`, `block_target` |
| `get_note`           | Retrieve note content & parsed metadata by ID, filename, or path                       | `identifier` (e.g. `20260530121554`, `20260530121554.estado.md`, or title)                                        |
| `create_note`        | Create a new structured note strictly inside `inbox/`                                  | `title`, `subtitle`, `body`, `language`, `tags`, `alias`, `link_block` (dict), `glossary_block` (dict)            |
| `link_notes`         | Connect note to another note or concept placeholder in backmatter block                | `source_id_or_path`, `target_slug_or_id`, `description`, `bidirectional`, `block_type`                            |
| `unlink_notes`       | Remove a link or concept placeholder from backmatter block                             | `source_id_or_path`, `target_slug_or_id`, `bidirectional`, `block_type`                                           |
| `promote_note`       | Move note from `inbox/` to `notes/` after verifying permanent criteria (5+ links/glos) | `note_id_or_path` (or `identifier`)                                                                               |
| `demote_note`        | Move permanent note from `notes/` back to `inbox/` resetting to draft status           | `note_id_or_path` (or `identifier`)                                                                               |
| `archive_note`       | Move note from `inbox/` or `notes/` to `archive/` preserving historical records        | `note_id_or_path` (or `identifier`)                                                                               |
| `unarchive_note`     | Restore archived note back to `inbox/` or `notes/` (validating if notes/)              | `note_id_or_path`, `destination` (`"inbox"` or `"notes"`)                                                         |
| `rename_note`        | Rename note title/slug, preserving 14-digit ID, and refactoring wikilinks in vault     | `note_id_or_path`, `new_title`, `new_slug`, `update_references`                                                   |
| `lint_note`          | Audit single note or vault for Zettelkasten schema, link count, and markdown syntax    | `identifier`, `all_notes`, `folder`                                                                               |
| `get_backlinks`      | Retrieve all incoming links referencing a note                                         | `note_id_or_path`                                                                                                 |
| `get_outgoing_links` | Retrieve all outgoing connections and concept placeholders from a note                 | `note_id_or_path`                                                                                                 |
| `create_canvas`      | Create an Obsidian JSON Canvas 1.0 map inside `maps/`                                  | `title`, `nodes`, `edges`, `language`, `tags`                                                                     |
| `list_tags`          | List all unique tags (counts hidden by default)                                        | `include_counts` (default `False`)                                                                                |
| `get_vault_stats`    | Global vault statistics (totals, archives, orphans, languages, avg char count)         | _(None)_                                                                                                          |

### MCP Resources

The server exposes read-only MCP resources for direct document retrieval:

| Resource URI Pattern     | MIME Type          | Description                                   |
| :----------------------- | :----------------- | :-------------------------------------------- |
| `slipbox://notes/{id}`   | `text/markdown`    | Direct access to permanent notes in `notes/`  |
| `slipbox://inbox/{id}`   | `text/markdown`    | Direct access to fleeting notes in `inbox/`   |
| `slipbox://archive/{id}` | `text/markdown`    | Direct access to archived notes in `archive/` |
| `slipbox://canvas/{id}`  | `application/json` | Direct access to JSON canvases in `maps/`     |

---

## Core Zettelkasten Workflows

### 1. Capturing Fleeting Notes (`inbox/`)

All new notes are created strictly in `inbox/` with automatically generated 14-digit timestamp IDs and kebab-case slugs:

1. Call `create_note`.
2. Provide a clear, atomic `title` and optional `subtitle`.
3. Add relevant topic tags in kebab-case (e.g., `["direito-administrativo", "teoria-geral"]`).
4. Pass structured key-value dictionaries for `link_block` and `glossary_block`. If target files do not exist yet, concept placeholder names are supported.

```json
// Example: create_note
{
  "title": "Aparato Estatal",
  "subtitle": "Estrutura Instrumental do Estado",
  "body": "O aparato estatal representa o conjunto tecnico e administrativo...",
  "language": "pt",
  "tags": ["direito-administrativo", "organizacao"],
  "link_block": {
    "20260530121554.estado": "conceito central de Estado",
    "Poder Publico": "capacidade de comando estatal (placeholder)"
  },
  "glossary_block": {
    "Orgaos Publicos": "centros de competencia despersonalizados"
  }
}
```

---

### 2. Searching & Discovering Connections

Before creating or linking notes, discover related existing thoughts:

- **Text or Regex Search**:
  ```json
  { "query": "soberania", "folder": "all" }
  ```
- **Taxonomy / Tag Matching**:
  ```json
  { "tags": ["concurrency", "distributed-systems"], "tag_match_mode": "all" }
  ```
- **Backlinks (Incoming)**:
  Use `get_backlinks` tool directly or `search_notes` with `links_to`:
  ```json
  { "note_id_or_path": "20260530121554" }
  ```
- **Forward Links (Outgoing)**:
  Use `get_outgoing_links` tool directly or `search_notes` with `links_from`:
  ```json
  { "note_id_or_path": "20260530121138" }
  ```
- **Finding Isolated / Orphan Notes**:
  ```json
  { "orphans_only": true }
  ```

---

### 3. Linking & Unlinking Notes

Use `link_notes` and `unlink_notes` to structure conceptual connections:

- If the target note exists in the vault, the tool links via `[[YYYYMMDDHHMMSS.slug]]: description`.
- If the target does not exist, the tool links via placeholder `[[Normal Concept Name]]: description`.
- Set `bidirectional=True` to also link back from the target note (if it exists).

```json
// Example: link_notes
{
  "source_id_or_path": "20260530121554",
  "target_slug_or_id": "20260530122128.governo",
  "description": "relacao de subordinacao e controle",
  "bidirectional": true,
  "block_type": "link-block"
}
```

---

### 4. Auditing Notes with `lint_note`

Run `lint_note` to check structural integrity:

- Single note audit:
  ```json
  { "identifier": "20260530121138" }
  ```
- Whole vault audit:
  ```json
  { "all_notes": true }
  ```

The tool reports:

- Schema and frontmatter validity
- Consistency between 14-digit ID and frontmatter date
- Filename pattern `YYYYMMDDHHMMSS.slug.md`
- Markdown syntax and delimiter closure
- Qualification for permanent note promotion (`link_block` >= 5, `glossary_block` >= 5, body chars >= 200)

---

### 5. Promoting Fleeting Notes to Permanent Notes (`notes/`)

Permanent notes represent mature, standalone knowledge. The `promote_note` tool strictly enforces:

1. Valid YAML frontmatter (`id`, `title`, `date`, `language`).
2. Exact alignment between 14-digit ID and frontmatter `date`.
3. Standard filename format (`YYYYMMDDHHMMSS.slug.md`).
4. Proper markdown syntax and delimiter closure.
5. Minimum of 5 valid references in `%% link-block %%`.
6. Minimum of 5 elements in `%% glossary-block %%`.
7. Body character length >= 200 characters.

```json
// Example: promote_note
{
  "note_id_or_path": "20260530121138"
}
```

If validation fails, the tool returns `success: false` with detailed `validation_errors`.

---

### 6. Archiving and Unarchiving Notes

When notes are superseded, obsolete, or completed:

- **Archive**:

  ```json
  // Example: archive_note
  { "note_id_or_path": "20260530121554" }
  ```

  Moves note to `archive/` and updates metrics.

- **Unarchive**:
  ```json
  // Example: unarchive_note
  { "note_id_or_path": "20260530121554", "destination": "inbox" }
  ```
  Can restore to `"inbox"` or `"notes"`. Restoring to `"notes"` enforces full permanent note validation.

---

### 7. Renaming Notes Safely

To rename a note title or slug without breaking vault integrity:

```json
// Example: rename_note
{
  "note_id_or_path": "20260530121554",
  "new_title": "Estado Moderno",
  "new_slug": "estado-moderno",
  "update_references": true
}
```

Features:

- Preserves the immutable 14-digit timestamp ID.
- Updates YAML frontmatter `title`.
- Updates top-level `# H1` header while preserving any subtitle.
- Renames file on disk atomically.
- When `update_references: true`, replaces old wikilinks across other notes and Obsidian `.canvas` files, with full rollback protection if an error occurs.

---

### 8. Creating Obsidian Canvas Maps (`maps/`)

Use `create_canvas` to visualize knowledge structures conforming to JSON Canvas 1.0:

```json
// Example: create_canvas
{
  "title": "Mapa de Teoria do Estado",
  "nodes": [
    {
      "id": "node-1",
      "type": "file",
      "file": "notes/20260530121554.estado.md",
      "x": 0,
      "y": 0,
      "width": 300,
      "height": 200
    },
    {
      "id": "node-2",
      "type": "text",
      "text": "### Soberania e Governo\nDesdobramentos do poder.",
      "x": 400,
      "y": 0,
      "width": 260,
      "height": 180
    }
  ],
  "edges": [
    {
      "id": "edge-1",
      "fromNode": "node-1",
      "fromSide": "right",
      "toNode": "node-2",
      "toSide": "left",
      "label": "fundamenta"
    }
  ]
}
```

---

## Formatting & Structural Rules

1. **Filename Convention**: Standard notes follow `YYYYMMDDHHMMSS.slug.md` (e.g. `20260530121554.estado.md`). Canvases follow `YYYYMMDDHHMMSS.slug.canvas`.
2. **YAML Frontmatter**: Every note must contain valid YAML frontmatter between `---` delimiters:
   ```yaml
   ---
   id: "20260530121554"
   title: Estado
   date: "2026-05-30 12:15:54"
   language: pt
   alias:
     - State
   tags:
     - direito-administrativo
     - teoria-geral
   ---
   ```
3. **Delimited Blocks**:
   - `%% link-block ... %%` for relationship links and annotations.
   - `%% glossary-block ... %%` for conceptual term definitions.
4. **Wikilinks**: Always reference existing notes using `[[ID.slug]]` (e.g. `[[20260530121554.estado]]`) or placeholders `[[Concept Name]]`.
