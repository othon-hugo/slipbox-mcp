# Rule: Slipbox Note Formatting & Structural Schema

## Purpose & Scope

This rule enforces strict textual, syntactic, and structural standards for all Markdown notes inside the Slipbox vault (`inbox/`, `notes/`, `archive/`, and `maps/`). Strict formatting is mandatory to guarantee compatibility with vault tools, database indices, and AST parsers.

## 1. Filename & Identification Standards

- **Naming Pattern**: `<timestamp_id>.<slug>.md`
  - `timestamp_id`: 14-digit creation timestamp `YYYYMMDDHHMMSS` down to the second.
  - `slug`: Lowercase kebab-case string summarizing the concept (no spaces, special characters, or accented letters).
- **Good Example**: `20260530121554.estado.md`, `20260905143000.distributed-locking.md`
- **Bad Example**: `Estado.md`, `2026-05-30-estado.md`, `20260530121554_Estado.md`

## 2. YAML Frontmatter Specification

Every note must open with valid YAML frontmatter between `---` delimiters at line 1, column 0:

```yaml
---
id: "20260905153000"
title: "Distributed Lock Manager"
abstract: "Coordination service providing mutually exclusive access to shared resources across distributed nodes via leases and fencing tokens."
date: "2026-09-05 15:30:00"
language: "en"
alias:
  - "DLM"
  - "Distributed Mutex"
tags:
  - distributed-systems
  - concurrency
---
```

### Frontmatter Schema Rules

- `id`: Exact 14-digit timestamp matching the filename.
- `title`: Reduced, concise concept title. **Never repeat the subtitle or H1 inside frontmatter `title`**.
- `abstract`: Self-contained summary strictly between 100 and 300 characters.
- `date`: Human-readable timestamp `YYYY-MM-DD HH:MM:SS` matching `id`.
- `language`: Language code (`"pt"` for Portuguese, `"en"` for English).
- `alias`: YAML list of synonyms, acronyms, or alternate names.
- `tags`: Lowercase kebab-case list of broad, stable knowledge domains.

#### Good vs. Bad Frontmatter Example

- **Bad**:
  ```yaml
  ---
  id: 2026-09-05T15:30:00Z
  title: Distributed Lock Manager — Synchronization in Replicated Systems
  tags: [Locking, DistributedSystems, CoolTech]
  ---
  ```
- **Good**:
  ```yaml
  ---
  id: "20260905153000"
  title: "Distributed Lock Manager"
  abstract: "Coordination service providing mutually exclusive access to shared resources across distributed nodes via leases and fencing tokens."
  date: "2026-09-05 15:30:00"
  language: "en"
  alias:
    - "DLM"
  tags:
    - distributed-systems
    - concurrency
  ---
  ```

## 3. Delimited Backmatter Blocks (Column 0 Rule)

> [!CAUTION]
> **Strict Column 0 Requirement**:
> `%% link-block` and `%% glossary-block` (and their closing `%%`) must begin **strictly at column 0 with no leading whitespace**. Any leading space breaks regex parsers and MCP tool ingestion.

- **Bad (Indented Delimiters Break Parser)**:
  ```markdown
  %% link-block
  - [[20260530121554.estado]]
  %%
  ```
- **Good (Column 0 Delimiters)**:

  ```markdown
  %% link-block
  - [[20260530121554.estado]]: Sovereign political organization exercising jurisdiction
  %%

  %% glossary-block
  - [[Habeas Corpus]]: Judicial action protecting bodily locomotion against illegal coercion — the emergency legal key.
  %%
  ```

## 4. Mermaid Diagram Formatting: Strict Label Quoting

> [!WARNING]
> **Mandatory Double Quotes on All Labels**:
> Every label in Mermaid diagrams—nodes, decision boxes, subgraphs, and edge annotations—**must be wrapped in double quotes `["..."]` and `-->|"..."|`**. Obsidian's parser crashes when encountering colons (`:`), parentheses (`()`), hyphens, or commas in unquoted labels.

- **Bad (Unquoted Labels Crash Parser)**:
  ```mermaid
  flowchart TD
      A[Client: sends auth token (JWT)] --> B{Token valid?}
      B -->|Yes: verified| C[Return HTTP 200 (OK)]
  ```
- **Good (Double-Quoted Labels)**:
  ```mermaid
  flowchart TD
      A["Client: sends auth token (JWT)"] --> B{"Token valid?"}
      B -->|"Yes: verified"| C["Return HTTP 200 (OK)"]
      B -->|"No: expired"| D["Return HTTP 401 (Unauthorized)"]
  ```

## 5. Prose Standard Over Fragmented Outlines

Explanations must be written in **continuous, articulated prose**, linking ideas with reasoned connectors (_"therefore"_, _"in contrast"_, _"consequently"_).

- **Forbidden**: Fragmenting explanatory prose into bullet lists of pseudo-glossaries (`- **Term**: short description`).
- **Permitted Uses of Lists**:
  1. Pure enumerations of discrete, parallel items without textual dependency.
  2. Numbered steps of a chronological sequence.
  3. `%% link-block` and `%% glossary-block` reference items.

#### Good vs. Bad Prose Example

- **Bad (List Cop-Out)**:
  > - **Iniciativa**: Fase em que o projeto de lei é proposto pelo autor competente.
  > - **Discussão**: Fase em que as comissões debatem o mérito e a constitucionalidade.
  > - **Votação**: Fase em que o plenário delibera pela aprovação ou rejeição.
- **Good (Continuous Prose)**:
  > _O processo legislativo ordinário desdobra-se em fases encadeadas, nas quais a conclusão de cada etapa condiciona a validade da seguinte. Inicia-se pela fase de iniciativa, em que a proposição legislativa é submetida por legitimado constitucional. Admitida a proposta, inaugura-se a fase de discussão, perante as comissões temáticas competentes, na qual são apreciados o mérito e a higidez constitucional do texto antes da deliberação plenária na fase de votação._

## 6. Callout Usage & Depth Floor

- **Callout Limits**: Maximum 4 per note. Allowed tags: `[!NOTE]`, `[!INFO]`, `[!WARNING]`, `[!TIP]`.
- **Core Content Rule**: Never hide essential conceptual definitions or mechanisms inside callouts; the main narrative must remain complete and linear without them.
- **Reference Depth Floor**: Core conceptual and encyclopedic reference notes must meet an architectural floor of **at least 8,000 characters**.
