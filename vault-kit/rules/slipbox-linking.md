# Rule: Slipbox Link Discovery, Formatting & Graph Integration

## Purpose & Scope

This rule governs how notes are connected within the Slipbox vault. The value of a Zettelkasten is determined by the density and semantic precision of its graph connections. This rule establishes mandatory pre-drafting link search, strict wikilink syntax, annotated relation standards, and zero-orphan enforcement.

---

## 1. Mandatory Pre-Drafting Reconnaissance

Before authoring any note or establishing links, the agent must perform reconnaissance on the vault:

1. **Search Existing Notes**: Query filenames, titles, aliases, and full text in `inbox/` and `notes/` (using MCP `search_notes` or ripgrep).
2. **Identify Existing Canonical Notes**: If a related concept already exists as a note, link directly to its canonical identifier `[[YYYYMMDDHHMMSS.slug]]`.
3. **Prevent Duplication**: Never create a note whose core concept already exists in the vault. Deepen the existing note or link to it as a specialization.

---

## 2. Backmatter-Only Links Invariant

All wikilinks (`[[...]]`) and Markdown links (`[text](destination)`) are strictly prohibited inside the body prose (everything before `%% link-block` / `%% glossary-block`), except when quoted literally inside fenced/indented code blocks or inline code spans (`` `...` ``).

- **In Prose**: Refer to concepts using clean plain text only.
- **In Backmatter**: Register every note connection in `%% link-block` via `add_note_link` and every conceptual term definition in `%% glossary-block` via `add_glossary_term`.

---

## 3. Wikilink Syntax Standards

Every link in the knowledge graph falls into one of two categories:

| Target Status           | Format                    | Example                     | When to Use                                                 |
| :---------------------- | :------------------------ | :-------------------------- | :---------------------------------------------------------- |
| **Existing Vault Note** | `[[YYYYMMDDHHMMSS.slug]]` | `[[20260530121554.estado]]` | The target file already exists in `inbox/` or `notes/`.     |
| **Prospective Concept** | `[[Title Case Concept]]`  | `[[Soberania Estatal]]`     | The concept is a planned or unformalized note in the graph. |

---

## 4. Annotated Relationship Law in `link-block`

Every entry in `%% link-block` must be formatted as:
`- [[target]]: <One substantive sentence explaining the conceptual relationship>`

### Strict Quality Criteria for Link Annotations

- **Must Explain Relationship Nature**: State whether the connection is taxonomic, compositional, prerequisite, contrastive, or downstream.
- **Forbidden**: Vague associative statements (e.g., _"related topic"_, _"see also"_, _"important connection"_).

#### Good vs. Bad Link Annotations Example

- **Bad (Vague & Uninformative)**:

  ```markdown
  %% link-block
  - [[20260530121554.estado]]: tema conexo
  - [[20260530121915.administração-pública]]: conceito relacionado
  - [[Poder de Policia]]: bom consultar
  %%
  ```

- **Good (Substantive Conceptual Relations)**:

  ```markdown
  %% link-block
  - [[20260530121554.estado]]: Sovereign political entity within which Public Administration functions as the instrumental executive apparatus
  - [[20260530121915.administração-pública]]: Direct organizational manifestation exercising state administrative competencies
  - [[Poder de Polícia]]: Administrative prerogative authorizing the restriction of individual rights in furtherance of the public interest
  %%
  ```

---

## 5. Zero-Orphan Rule for Permanent Notes

An orphan is a note with zero incoming and zero outgoing links.

- **Promotion Invariant**: No fleeting note in `inbox/` may be promoted to `notes/` without at least **five outgoing conceptual links** in its `%% link-block` and **zero inline links** in its body prose.
- **Bidirectional Weaving**: Whenever possible, connect new notes reciprocally using `add_note_link(identifier, target, description, bidirectional=True)` so existing notes point back to the new entry.

---

## 6. Scenarios: Good vs. Bad LLM Linking

### Scenario 1: Authoring a Note on a Specialized Concept

- **Topic**: `Processo Legislativo Sumário` (Urgent Legislative Procedure)
- **Bad LLM Action**:
  Writes the note and leaves `%% link-block` empty or creates generic links to `[[Direito]]` and `[[Leis]]`.
- **Good LLM Action**:
  Searches vault for legislative process notes:
  - Finds `20260609134953.Processo Legislativo Ordinário.md`
  - Finds `20260609160520.Espécies Legislativas.md`
  - Finds `20260610142935.Projeto de Lei.md`
    Constructs precision links:

  ```markdown
  %% link-block
  - [[20260609134953.Processo Legislativo Ordinário]]: Benchmark parliamentary procedure from which the summary process deviates through truncated constitutional deadlines
  - [[20260610142935.Projeto de Lei]]: Legislative instrument subject to executive urgency request under article 64 of the Federal Constitution
  - [[20260609160520.Espécies Legislativas]]: Normative acts capable of being processed under constitutional urgency regimes
  %%
  ```
