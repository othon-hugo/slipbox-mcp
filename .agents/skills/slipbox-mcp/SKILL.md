---
name: slipbox-mcp
description: Use when managing, searching, creating, updating, or promoting Zettelkasten knowledge notes, wikilinks, backlinks, tags, and slipbox vaults via the slipbox MCP tools.
---

# Slipbox MCP Skill

## Overview

The `slipbox-mcp` skill guides the agent in managing a digital Zettelkasten / Slipbox knowledge base using structured MCP tools. It enforces atomic note principles, standard timestamp identification (`YYYYMMDDHHMMSS`), YAML frontmatter integrity, delimited metadata blocks, and bidirectional wikilinking.

---

## When to Use

Use this skill when:

- Creating fleeting or literature notes in `inbox/`.
- Promoting validated, permanent atomic notes to `notes/`.
- Searching for concepts, tags, backlinks (`links_to`), forward links (`links_from`), or unconnected notes (`orphans_only`).
- Updating existing notes without breaking YAML frontmatter, `%% link-block %%`, or `%% glossary-block %%`.
- Inspecting taxonomy (`list_tags`) or vault health metrics (`get_vault_stats`).

Do **NOT** use this skill for:

- Generic project file editing outside the Slipbox vault folders (`inbox/`, `notes/`, `maps/`).
- Managing non-markdown binary assets directly (use standard filesystem tools).

---

## MCP Tools Quick Reference

| Tool              | Purpose                                                                     | Key Arguments                                                                                               |
| :---------------- | :-------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------- |
| `search_notes`    | Filter notes by text, regex, tag, date range, links, or orphan status       | `query`, `tags`, `tag_match_mode`, `links_to`, `links_from`, `orphans_only`, `folder`, `block_target`       |
| `get_note`        | Retrieve note content & parsed metadata by ID, filename, or path            | `identifier` (e.g. `20260530121554`, `20260530121554.estado.md`, or title)                                  |
| `create_note`     | Create a new structured note with frontmatter and blocks                    | `title`, `subtitle`, `body`, `folder` (`inbox` \| `notes`), `tags`, `alias`, `link_block`, `glossary_block` |
| `update_note`     | Modify or append to body, tags, aliases, or blocks safely                   | `note_id_or_path`, `append_body`, `append_tags`, `append_links`, `append_glossary`, `title`, `body`         |
| `promote_note`    | Move fleeting note from `inbox/` to `notes/` with permanent integrity check | `note_id_or_path`, `overwrite`                                                                              |
| `list_tags`       | List all unique tags with usage frequency counts                            | _(None)_                                                                                                    |
| `get_vault_stats` | Global vault statistics (totals, orphans, languages, avg char count)        | _(None)_                                                                                                    |

---

## Core Zettelkasten Workflows

### 1. Capturing Fleeting Notes (`inbox/`)

When capturing a new idea, reference, or preliminary summary:

1. Call `create_note` with `folder="inbox"`.
2. Provide a clear, atomic `title` and optional `subtitle`.
3. Add relevant topic tags in kebab-case (e.g., `["direito-administrativo", "teoria-geral"]`).
4. If related notes are known, link them in `link_block` using `[[YYYYMMDDHHMMSS.slug]]` format.

```json
// Example: create_note
{
  "title": "Aparato Estatal",
  "subtitle": "Estrutura Instrumental do Estado",
  "body": "O aparato estatal representa o conjunto técnico e administrativo...",
  "folder": "inbox",
  "lang": "pt",
  "tags": ["direito-administrativo", "organizacao"],
  "link_block": ["[[20260530121554.estado]]: conceito central de Estado"],
  "glossary_block": [
    "[[Orgaos Publicos]]: centros de competencia despersonalizados"
  ]
}
```

---

### 2. Searching & Discovering Connections

Before creating or updating notes, discover related existing thoughts:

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

### 3. Promoting Fleeting Notes to Permanent Notes (`notes/`)

Permanent notes represent refined, standalone knowledge that must link to other ideas in the web of thoughts.

1. Review the note in `inbox/` using `get_note(identifier)`.
2. Ensure the note contains at least one outgoing link in `%% link-block %%` or body text to prevent orphans.
3. Call `promote_note`:
   ```json
   {
     "note_id_or_path": "20260530121138",
     "overwrite": false
   }
   ```
4. Verify the returned `validation_errors` is empty.

---

### 4. Updating Notes & Appending Connections

Use `update_note` to incrementally expand notes without overwriting the entire document:

- **Append insights**: Pass `append_body="New paragraph..."`
- **Add new tags**: Pass `append_tags=["novo-topico"]`
- **Add related links**: Pass `append_links=["[[20260530122128.governo]]: orgao diretivo"]`
- **Add glossary items**: Pass `append_glossary=["[[Soberania]]: poder supremo"]`

```json
// Example: update_note
{
  "note_id_or_path": "20260530121554",
  "append_tags": ["teoria-politica"],
  "append_links": [
    "[[20260530122128.governo]]: relacao de subordinacao e controle"
  ]
}
```

---

## Formatting & Structural Rules

1. **Filename Convention**: Standard notes follow `YYYYMMDDHHMMSS.slug.md` (e.g. `20260530121554.estado.md`).
2. **YAML Frontmatter**: Every note must contain valid YAML frontmatter between `---` delimiters:
   ```yaml
   ---
   id: "20260530121554"
   title: Estado
   date: "2026-05-30 12:15:54"
   lang: pt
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
4. **Wikilinks**: Always reference notes using `[[ID.slug]]` or `[[ID.slug|Custom Display Text]]`.

---

## Common Mistakes & Antipatterns

| Mistake                                    | Why it Fails                                                              | Correct Approach                                           |
| :----------------------------------------- | :------------------------------------------------------------------------ | :--------------------------------------------------------- |
| Writing raw files directly with file tools | Bypasses frontmatter validation, block serialization, and slug formatting | Always use `create_note`, `update_note`, or `promote_note` |
| Overwriting body when appending            | Erases previous knowledge and annotations                                 | Use `append_body`, `append_tags`, `append_links`           |
| Promoting without links                    | Permanent notes without connections become unreachable orphans            | Add wikilinks in `link_block` before promoting             |
| Using ad-hoc non-timestamp IDs             | Breaks date-based chronological ordering and unique referencing           | Let `create_note` auto-generate 14-digit timestamp IDs     |
