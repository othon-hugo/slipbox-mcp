---
name: slipbox-mcp
description: Use when managing, searching, creating, linking, unlinking, or promoting Zettelkasten knowledge notes, wikilinks, backlinks, tags, canvases, and slipbox vaults via the slipbox MCP tools.
---

# Slipbox MCP Skill

## Overview

The `slipbox-mcp` skill guides the agent in managing a digital Zettelkasten / Slipbox knowledge base using structured MCP tools. It enforces atomic note principles, standard timestamp identification (`YYYYMMDDHHMMSS`), YAML frontmatter integrity, delimited metadata blocks, bidirectional wikilinking, and Obsidian Canvas generation.

---

## When to Use

Use this skill when:

- Creating fleeting or literature notes strictly in `inbox/`.
- Promoting validated, permanent atomic notes to `notes/`.
- Creating Obsidian Canvas maps in `maps/`.
- Connecting or disconnecting notes with `link_notes` or `unlink_notes`.
- Searching for concepts, tags, backlinks (`links_to`), forward links (`links_from`), or unconnected notes (`orphans_only`).
- Inspecting taxonomy (`list_tags`) or vault health metrics (`get_vault_stats`).

Do **NOT** use this skill for:

- Generic project file editing outside the Slipbox vault folders (`inbox/`, `notes/`, `maps/`).
- Managing non-markdown binary assets directly (use standard filesystem tools).
- Directly modifying or querying the internal SQLite index (`vault/vault.db`) with text tools. The database is synchronized automatically by the MCP server (or via CLI `--sync-db`).

---

## MCP Tools Quick Reference

| Tool              | Purpose                                                                      | Key Arguments                                                                                                     |
| :---------------- | :--------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------- |
| `search_notes`    | Filter notes by text, regex, tag, language, links, or orphan status          | `query`, `tags`, `tag_match_mode`, `language`, `links_to`, `links_from`, `orphans_only`, `folder`, `block_target` |
| `get_note`        | Retrieve note content & parsed metadata by ID, filename, or path             | `identifier` (e.g. `20260530121554`, `20260530121554.estado.md`, or title)                                        |
| `create_note`     | Create a new structured note strictly inside `inbox/`                        | `title`, `subtitle`, `body`, `language`, `tags`, `alias`, `link_block` (dict), `glossary_block` (dict)            |
| `link_notes`      | Connect note to another note or concept placeholder in backmatter block      | `source_id_or_path`, `target_slug_or_id`, `description`, `bidirectional`, `block_type`                            |
| `unlink_notes`    | Remove a link or concept placeholder from backmatter block                   | `source_id_or_path`, `target_slug_or_id`, `bidirectional`, `block_type`                                           |
| `promote_note`    | Move fleeting note from `inbox/` to `notes/` with permanent integrity check  | `note_id_or_path` (or `identifier`)                                                                               |
| `demote_note`     | Move permanent note from `notes/` back to `inbox/` resetting to draft status | `note_id_or_path` (or `identifier`)                                                                               |
| `create_canvas`   | Create an Obsidian JSON Canvas 1.0 map inside `maps/`                        | `title`, `nodes`, `edges`, `language`, `tags`                                                                     |
| `list_tags`       | List all unique tags (counts hidden by default)                              | `include_counts` (default `False`)                                                                                |
| `get_vault_stats` | Global vault statistics (totals, orphans, languages, avg char count)         | _(None)_                                                                                                          |

### MCP Resources

The server exposes read-only MCP resources for direct document retrieval:

| Resource URI Pattern    | MIME Type          | Description                                  |
| :---------------------- | :----------------- | :------------------------------------------- |
| `slipbox://notes/{id}`  | `text/markdown`    | Direct access to permanent notes in `notes/` |
| `slipbox://inbox/{id}`  | `text/markdown`    | Direct access to fleeting notes in `inbox/`  |
| `slipbox://canvas/{id}` | `application/json` | Direct access to JSON canvases in `maps/`    |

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
  "body": "O aparato estatal representa o conjunto técnico e administrativo...",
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
- **Backlinks (Who links to this note?)**:
  ```json
  { "links_to": "20260530121554.estado" }
  ```
- **Forward Links (What does this note link to?)**:
  ```json
  { "links_from": "20260530121138" }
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

```json
// Example: unlink_notes
{
  "source_id_or_path": "20260530121554",
  "target_slug_or_id": "20260530122128.governo",
  "bidirectional": true
}
```

---

### 4. Promoting Fleeting Notes to Permanent Notes (`notes/`)

Permanent notes represent refined, standalone knowledge that must link to other ideas in the web of thoughts.

1. Review the note in `inbox/` using `get_note(identifier)`.
2. Ensure the note contains at least one outgoing link in `%% link-block %%` or body text to prevent orphans.
3. Call `promote_note`:
   ```json
   {
     "note_id_or_path": "20260530121138"
   }
   ```
4. Verify the returned `validation_errors` is empty.

---

### 5. Demoting Permanent Notes to Fleeting Notes (`inbox/`)

When a permanent note in `notes/` requires major rethinking or needs to return to draft/fleeting status:

1. Call `demote_note`:
   ```json
   {
     "note_id_or_path": "20260530121554"
   }
   ```
2. The note is safely moved back to `inbox/` and the SQLite index is synchronized automatically.

---

### 6. Creating Obsidian Canvas Maps (`maps/`)

Use `create_canvas` to visualize knowledge structures, concept maps, or study boards conforming to JSON Canvas 1.0:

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

### 7. Editing Note Prose

Because automated document-wide rewriting tools are dangerous to note integrity, `update_note` is deprecated/removed.
To edit existing prose:

1. Use standard filesystem tools (`replace_file_content` or `multi_replace_file_content`).
2. Preserve existing YAML frontmatter and `%% link-block %%` / `%% glossary-block %%` boundaries.
3. Use `link_notes` and `unlink_notes` for modifying relationship blocks.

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

---

## Common Mistakes & Antipatterns

| Mistake                                        | Why it Fails                                                                 | Correct Approach                                           |
| :--------------------------------------------- | :--------------------------------------------------------------------------- | :--------------------------------------------------------- |
| Specifying destination folder in `create_note` | `create_note` strictly writes to `inbox/` to ensure review before promotion  | Use `create_note` then `promote_note` when ready           |
| Attempting to use removed `update_note`        | `update_note` has been removed to protect against destructive LLM overwrites | Edit files directly with editor tools, or use `link_notes` |
| Promoting without links                        | Permanent notes without connections become unreachable orphans               | Add wikilinks in `link_block` before promoting             |
| Manually naming canvas or note files           | Breaks monotonic timestamping and slug collision avoidance                   | Use `create_note` and `create_canvas` to handle naming     |
| Directly modifying `vault/vault.db`            | Bypasses filesystem single-source-of-truth and transaction invariants        | Let MCP sync automatically or run `slipbox-mcp --sync-db`  |
