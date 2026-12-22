---
name: slipbox-mcp
description: Use when managing, searching, creating, linking, unlinking, promoting, archiving, unarchiving, renaming, auditing, inspecting, or normalizing Zettelkasten knowledge notes, wikilinks, backlinks, tags, canvases, and Slipbox vaults via the configured Slipbox MCP server tools.
---

# Slipbox MCP Skill (Beta)

## Overview

The `slipbox-mcp` skill guides AI agents in managing a digital Zettelkasten / Slipbox knowledge base using domain-oriented MCP tools exposed by the configured Slipbox MCP server (refer to the vault's `AGENTS.md` for the active server name when multiple Slipbox servers are connected). It strictly enforces atomic note principles, monotonic 14-digit timestamp identification (`YYYYMMDDHHMMSS`), YAML frontmatter integrity, abstract character constraints (100-300 characters), delimited metadata blocks, bidirectional wikilinking, Obsidian Canvas generation, permanent note specification audits, archive management, safe reference-preserving renaming, and AST-level markdown normalization.

## When to Use

Use this skill when:

- Creating fleeting or literature notes strictly in `inbox/` via `create_note`.
- Promoting validated, permanent atomic notes to `notes/` via `promote_note` or in batch via `promote_notes` (requiring 5+ links, 5+ glossary items, and 1,000+ characters of prose, with a recommended depth floor of 8,000 characters).
- Demoting notes back to `inbox/` for revisions via `demote_note`.
- Archiving notes to `archive/` via `archive_note` or restoring them with `unarchive_note` (strictly returns to `inbox/`).
- Renaming notes safely while updating all wikilink references in markdown files and canvas maps via `rename_note_slug`.
- Updating notes granularly: `update_title`, `update_subtitle`, `update_abstract`, `update_body`, `append_body`, `patch_body_pattern`, `replace_section`, `update_tags`, `update_aliases`.
- Managing link and glossary blocks: `add_note_link`, `add_note_links` (batch), `remove_note_link`, `add_glossary_term`, `add_glossary_terms` (batch), `remove_glossary_term`.
- Inspecting note structure, headings, or individual sections via `read_note` or `inspect_note(section_heading=...)`.
- Tracing incoming backlinks, forward links, and canvas references via `trace_connections`.
- Auditing note compliance and vault references: `audit_note`, `audit_notes` (batch), `audit_frontmatter`, `audit_backmatter`, `audit_file_references`.
- Standardizing markdown formatting and whitespace via `normalize_note`.
- Creating Obsidian Canvas maps in `maps/` via `create_canvas` or reading via `read_canvas`.
- Searching for concepts, tags, and text via `search_notes`.
- Inspecting taxonomy (`inspect_vault_taxonomy`) or vault health metrics (`inspect_vault_health`).
- Rebuilding the SQLite read model via `sync_read_model`.

Do **NOT** use this skill for:

- Generic project file editing outside the Slipbox vault folders (`inbox/`, `notes/`, `archive/`, `maps/`).
- Directly editing SQLite read model files (`.slipbox.db`) with raw SQL or file tools. Always use MCP tools (`sync_read_model`) or the administrative CLI (`slipbox-cli vault sync`).

## MCP Tools Quick Reference

### 1. Lifecycle Operations

| Tool               | Purpose                                                      | Key Arguments                                                                                        |
| :----------------- | :----------------------------------------------------------- | :--------------------------------------------------------------------------------------------------- |
| `create_note`      | Creates a new fleeting note in `inbox/` with monotonic ID    | `title`, `subtitle`, `abstract`, `body`, `language`, `tags`, `alias`, `link_block`, `glossary_block` |
| `promote_note`     | Moves note from `inbox/` to `notes/` after full policy check | `identifier` (14-digit ID, slug, or relative path)                                                   |
| `promote_notes`    | Batch-promotes multiple notes from `inbox/` to `notes/`      | `identifiers` (optional list), `from_inbox` (bool)                                                   |
| `demote_note`      | Moves note from `notes/` back to `inbox/` for revision       | `identifier`                                                                                         |
| `archive_note`     | Moves note from `inbox/` or `notes/` to `archive/`           | `identifier`                                                                                         |
| `unarchive_note`   | Restores archived note strictly to `inbox/` for review       | `identifier`                                                                                         |
| `rename_note_slug` | Renames note filename slug, updating references across vault | `identifier`, `new_slug`                                                                             |

### 2. Granular Updates

| Tool                 | Purpose                                                                       | Key Arguments                          |
| :------------------- | :---------------------------------------------------------------------------- | :------------------------------------- |
| `update_title`       | Updates frontmatter title and H1 without changing slug                        | `identifier`, `new_title`              |
| `update_subtitle`    | Updates or removes H1 subtitle                                                | `identifier`, `new_subtitle`           |
| `update_abstract`    | Updates abstract with 100-300 character boundary validation                   | `identifier`, `new_abstract`           |
| `update_body`        | Replaces note body prose preserving H1 and backmatter (warns on inline links) | `identifier`, `new_body`               |
| `append_body`        | Appends text to end of prose section (warns on inline links)                  | `identifier`, `text_to_append`         |
| `patch_body_pattern` | Regex search-and-replace within body prose (warns on inline links)            | `identifier`, `pattern`, `replacement` |
| `replace_section`    | Replaces only the content under a specific Markdown heading in prose          | `identifier`, `heading`, `new_content` |
| `update_tags`        | Modifies tags (`add`, `remove`, `replace`)                                    | `identifier`, `tags`, `mode`           |
| `update_aliases`     | Modifies aliases (`add`, `remove`, `replace`)                                 | `identifier`, `aliases`, `mode`        |

### 3. Block-Level Management

| Tool                   | Purpose                                                     | Key Arguments                                          |
| :--------------------- | :---------------------------------------------------------- | :----------------------------------------------------- |
| `add_note_link`        | Appends a wikilink to the note's Links section              | `identifier`, `target`, `description`, `bidirectional` |
| `add_note_links`       | Batch-appends multiple wikilinks in a single atomic write   | `identifier`, `links` (dict), `bidirectional`          |
| `remove_note_link`     | Removes a wikilink from the note's Links section            | `identifier`, `target`, `bidirectional`                |
| `add_glossary_term`    | Adds a conceptual term and definition to Glossary section   | `identifier`, `term`, `definition`                     |
| `add_glossary_terms`   | Batch-adds multiple glossary terms in a single atomic write | `identifier`, `terms` (dict)                           |
| `remove_glossary_term` | Removes a conceptual term from Glossary section             | `identifier`, `term`                                   |

### 4. Inspection & Graph Tracing

| Tool                | Purpose                                                                | Key Arguments                                                   |
| :------------------ | :--------------------------------------------------------------------- | :-------------------------------------------------------------- |
| `read_note`         | Returns complete parsed note DTO                                       | `identifier`                                                    |
| `inspect_note`      | Granular structural inspection of fields or a single `section_heading` | `identifier`, `fields`, `section_heading`, `body_preview_chars` |
| `read_canvas`       | Reads Obsidian JSON Canvas map                                         | `name`                                                          |
| `trace_connections` | Traces incoming backlinks, forward links, and canvas references        | `identifier`                                                    |

### 5. Auditing & Normalization

| Tool                    | Purpose                                                                             | Key Arguments                                 |
| :---------------------- | :---------------------------------------------------------------------------------- | :-------------------------------------------- |
| `audit_note`            | Audits note against PermanentNotePolicy (including zero inline links in body prose) | `identifier`                                  |
| `audit_notes`           | Batch-audits multiple notes or an entire folder returning compact diagnostics       | `identifiers`, `folder`, `min_chars`          |
| `audit_frontmatter`     | Validates frontmatter fields, titles, and abstract                                  | `identifier`                                  |
| `audit_backmatter`      | Validates link/glossary block density and checks for inline links leaking in prose  | `identifier`                                  |
| `audit_file_references` | Identifies broken or unresolved file references                                     | `folder` (`all`, `inbox`, `notes`, `archive`) |
| `normalize_note`        | Standardizes whitespace, frontmatter, and AST structure                             | `identifier`                                  |

### 6. Vault & Canvas

| Tool                     | Purpose                                                      | Key Arguments                                                                |
| :----------------------- | :----------------------------------------------------------- | :--------------------------------------------------------------------------- |
| `search_notes`           | Faceted search across notes (compact by default; `limit=15`) | `query`, `folder`, `tags`, `is_regex`, `limit`, `offset`, `include_abstract` |
| `inspect_vault_health`   | Global metrics on notes, folders, links, and orphans         | _(None)_                                                                     |
| `inspect_vault_taxonomy` | Tag usage frequencies across the vault                       | _(None)_                                                                     |
| `sync_read_model`        | Rebuilds SQLite read model from filesystem aggregates        | _(None)_                                                                     |
| `create_canvas`          | Creates Obsidian JSON Canvas map in `maps/`                  | `title`, `slug`, `nodes`, `edges`, `tags`, `language`                        |

## MCP Resources

| URI                            | Content                                              |
| :----------------------------- | :--------------------------------------------------- |
| `slipbox://notes/{identifier}` | JSON representation of a note by ID, slug, or path   |
| `slipbox://canvases/{name}`    | JSON structure of an Obsidian Canvas map             |
| `slipbox://vault/health`       | Real-time aggregate health metrics and orphan counts |
| `slipbox://vault/taxonomy`     | Frequency-ordered list of all vault tags             |

## Core Business Invariants for Agents

1. **Fleeting First**: All new notes MUST be created in `inbox/`. Never attempt to create notes directly in `notes/`.
2. **Permanent Promotion Criteria**: A note cannot be promoted to `notes/` unless it passes `PermanentNotePolicy`:
   - Valid 14-digit numeric ID matching the creation date.
   - Frontmatter `title` matching H1 without subtitles (`TitleConsistencyRule`).
   - Backmatter delimiters (`%% link-block`, `%% glossary-block`, `%%`) strictly at column 0 (`ColumnZeroDelimitersRule`).
   - At least 5 non-duplicate, non-self wikilinks in the Links block with substantive descriptions.
   - At least 5 non-duplicate glossary terms in the Glossary block (advisory warning if missing `—` cognitive peg).
   - Abstract between 100 and 300 characters.
   - Body prose of at least 1,000 characters (`ERROR` below 1,000; advisory `WARNING` below 8,000 depth floor).
   - Zero inline wikilinks (`[[...]]`) or Markdown links (`[text](destination)`) in body prose outside fenced/indented code blocks and inline code spans (`NoInlineLinksInBodyRule`).
   - Zero emojis across metadata, prose, links, and glossary (`NoEmojisRule`).
   - All Mermaid node and edge labels enclosed in double quotes (`MermaidQuotedLabelsRule`).
   - At most 4 Obsidian callouts using only `NOTE`, `INFO`, `WARNING`, or `TIP` (`CalloutConstraintsRule`).
3. **Token-Efficient MCP Usage**: Mutation tools return compact summaries (omitting full prose `body`). Prefer batch tools (`add_note_links`, `add_glossary_terms`, `audit_notes`, `promote_notes`), compact `search_notes` (`include_abstract=False`), and section-level reads/edits (`inspect_note(section_heading=...)`, `replace_section`) to minimize token consumption.
4. **Backmatter-Only Links Invariant**: All note connections and conceptual references MUST reside exclusively in `%% link-block` and `%% glossary-block`. Body prose must refer to concepts in plain text only. Mutation tools (`create_note`, `update_body`, `append_body`, `patch_body_pattern`, `normalize_note`) emit advisory warnings when inline links appear in prose, while `audit_note`, `audit_backmatter`, and `promote_note` report violations and block promotion.
5. **Strict Unarchive Invariant**: `unarchive_note` ALWAYS restores notes to `inbox/`. To move back to `notes/`, run `promote_note`.
6. **Normalized Relative Paths**: Never use absolute filesystem paths in wikilinks or database records. Always use relative paths normalized from the vault root (e.g. `notes/20260530121554.estado.md`).
7. **No Emojis**: Absolute zero emojis in notes, frontmatter, commit messages, or responses.
