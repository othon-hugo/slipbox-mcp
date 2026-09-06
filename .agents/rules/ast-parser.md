# AST Parser Rules for Slipbox MCP

This document governs the parsing, inspection, and serialization of CommonMark documents within Slipbox MCP.

## 1. The AST Engine (`markdown-it-py`)

All document parsing and structural mutations must use a mature CommonMark Abstract Syntax Tree (AST) parser. In Slipbox MCP Beta, the engine is built on `markdown-it-py`.

- **Fragile Regex Prohibition**:
  - Regular expressions must **never** be used for whole-document parsing, frontmatter extraction, heading detection, or link extraction.
  - Regex is strictly confined to targeted body-level string replacement via `patch_note_body_pattern`.

---

## 2. Tokenizer Architecture & Custom Delimiters

Slipbox notes contain specialized domain blocks and syntax:

1. **Frontmatter**: YAML block enclosed in `---` at the very beginning of the file. Parsed into structured metadata via `pyyaml` with strict schema validation.
2. **Backmatter Blocks**: Obsidian comment delimiters (`%% link-block %%` and `%% glossary-block %%`).
   - Parsed into dedicated AST tokens (`slipbox_block_open`, `slipbox_block_close`).
   - Bullets inside blocks are parsed as structured entries.
3. **Wikilinks**: `[[target]]` or `[[target|display]]` syntax.
   - Parsed as custom inline tokens (`wikilink`).
   - Categorized into file anchors (`YYYYMMDDHHMMSS.slug`) and conceptual terms (`Termo`).

---

## 3. Round-Trip Fidelity & Surgical Modifications

- **Lossless Round-Trip**: Parsing a valid document into the AST and serializing it back must produce an identical file without unintended whitespace shifts, line-ending alterations, or lost comments.
- **Surgical Updates**:
  - `update_note_title`: Modifies YAML `title` and first `# H1` token without disturbing paragraphs or block sections.
  - `update_note_abstract`: Replaces only the frontmatter `abstract` field.
  - `update_note_body`: Replaces only the prose tokens between `# H1` and the first `%%` block, keeping metadata and blocks intact.
  - `add_note_link` / `remove_note_link`: Modifies only the list tokens inside `%% link-block %%`.
