---
name: slipbox-note-authoring
description: Workflow for agents receiving user requests, verifying atomicity, enforcing epistemic de-biasing, executing 4-tier vault reconnaissance, discovering links across 5 axes, and authoring technically rigorous Zettelkasten notes.
---

# Workflow: Note Authoring & Structuring

## Overview

This workflow governs how an AI agent receives user input, validates conceptual boundaries, prevents context contamination, researches existing vault assets, and authors atomic permanent notes in the Slipbox.

---

## Stage 1: User Input Reception & Atomicity Triage

When a user requests the creation of a note, the agent must immediately evaluate the conceptual scope against the **Atomicity Law**: _One note = One single concept, insight, principle, or mechanism._

```mermaid
flowchart TD
    Req["User Request Received"] --> Check{"Is the request strictly atomic?"}
    Check -->|"Yes: Single Concept"| Gen["Stage 2: Epistemic Generalization Check"]
    Check -->|"No: Multi-Subject / Survey / Comparison"| Push["Execute Pushback Protocol"]
    Push --> Options["Propose Deconstructed Roadmap (MOC vs. Atomic Spoke Notes)"]
    Options --> Align["Obtain User Alignment Before Drafting"]
```

### 1.1 Detection Signals for Non-Atomic Requests

- **Comparative Multi-Subjects**: Prompts requesting comparisons across separate systems (e.g., _"Compare TCP vs UDP"_ or _"Explain SQL and NoSQL"_).
- **Macro-Domain Surveys**: Prompts asking for an overview of an entire field (e.g., _"Write a note on the Brazilian Tax System and all its taxes"_).
- **Protocol & Sub-Mechanism Bundling**: Prompts requesting a framework alongside all specialized flows (e.g., _"Explain OAuth 2.0 and all its grant types"_).
- **Abstraction vs. Instance Conflation**: Merging theoretical models with specific implementations (e.g., _"Relational Model and PostgreSQL"_).

### 1.2 The Pushback / Confrontation Protocol

Never blindly generate a monolithic note for a compound prompt. Instead:

1. **Acknowledge and Diagnose**: Explain why bundling concepts undermines long-term composability in the knowledge graph.
2. **Deconstruct**: Break the topic into a Root Concept / MOC Hub and independent child atomic notes.
3. **Propose Roadmap Options**: Recommend drafting a structural MOC Hub or the foundational atomic note.
4. **Obtain Alignment**: Await user confirmation before writing code or files.

---

## Stage 2: Epistemic Generalization vs. Contextual Conversational Bias

### 2.1 The Core Law of Epistemic Neutrality

**A note must never be narrowed or distorted by the transient context of the conversation in which it was requested.**

A Slipbox note is a permanent intellectual reference asset intended to be linked across completely disparate contexts years later. If an agent allows the conversational theme to dictate the conceptual definition, the note becomes contaminated and non-reusable.

### 2.2 The Canonical Example: "Artificial Intelligence in Society"

- **Contaminated Scenario**: A user is discussing ethics, sociology, and labor displacement, and says: _"Write a note on Artificial Intelligence."_
- **Wrong Agent Behavior (Contextually Biased)**:
  The agent writes a note titled `Artificial Intelligence` whose opening definition focuses on "a transformative technology that impacts modern human labor, raises ethical concerns, and redefines social governance."
  _Result_: The note is ruined. A future note on _A_ Search*, *Alpha-Beta Pruning*, or *Convolutional Neural Networks\* cannot cleanly link to it as an abstract computational foundation.
- **Correct Agent Behavior (Epistemic Generalization)**:
  The agent writes `Artificial Intelligence` as an objective, domain-agnostic computational science:
  > _"Artificial Intelligence is the branch of computer science and applied mathematics dedicated to constructing computational agents that perceive environmental inputs, build internal models, and execute rational decision policies to maximize an objective performance measure."_
  > Societal impacts, ethics, and economic displacement are placed into downstream linked notes (e.g., `Impactos Sociais da Inteligência Artificial`) or a late contextual section.

### 2.3 De-Biasing Checklist

Before drafting any note, answer these three questions:

1. **Context Stripping**: If this note were read by someone who has zero knowledge of the current chat, does it still read as an objective, universal definition?
2. **Cross-Domain Reusability**: Can this note serve as a prerequisite in completely unrelated disciplines (e.g., in systems engineering, pure math, or biology)?
3. **Boundary Placement**: Are local conversational nuances properly relegated to downstream specialization notes or late applications sections?

---

## Stage 3: Vault Reconnaissance (The 4-Tier Search Methodology)

Never create a note in isolation. Before authoring, run the 4-tier reconnaissance routine:

```mermaid
flowchart TD
    T1["Tier 1: Exact Slug & ID Lookup (find_by_name, ls)"] --> T2["Tier 2: Title & Alias Matching (search_notes)"]
    T2 --> T3["Tier 3: Full-Text Keyword Search (search_notes, ripgrep)"]
    T3 --> T4["Tier 4: Graph Topology Inspection (backlinks, neighbors)"]
```

1. **Tier 1: Exact Slug Lookup**: Inspect `notes/` and `inbox/` for files with matching slugs (e.g., `*analise-lexica*`). Avoid duplicate authoring if an existing note merely needs enrichment.
2. **Tier 2: Title and Alias Matching**: Query frontmatter titles and aliases (e.g., searching `AST` must find `arvore-sintatica-abstrata`).
3. **Tier 3: Full-Text Search**: Use `search_notes(query="...", folder="all")` or ripgrep across the vault to detect related concepts mentioned in body prose.
4. **Tier 4: Graph Traversal**: Inspect incoming and outgoing links of neighboring notes to identify reciprocal connection opportunities.

---

## Stage 4: Link Discovery & Bidirectional Graph Weaving

### 4.1 The 5 Relationship Axes

Every permanent note must weave connections along these five conceptual dimensions:

1. **Taxonomic Axis (Hypernym)**: What broader category encompasses this concept? (e.g., `TCP` $\to$ `Protocolo de Camada de Transporte`).
2. **Compositional Axis (Meronym)**: What structural components or stages form this concept? (e.g., `Stack Frame` $\to$ `Ponteiro de Quadro`).
3. **Prerequisite Axis (Foundational Dependents)**: What must be understood before this note? (e.g., `SSA` $\to$ `Grafo de Fluxo de Controle`).
4. **Contrastive Axis (Alternatives/Antonyms)**: What competing mechanism solves the same problem? (e.g., `Linear Scan` $\leftrightarrow$ `Coloração de Grafos`).
5. **Downstream Axis (Effects/Applications)**: What concrete consequences or architectures emerge from this? (e.g., `Spill de Memória` $\to$ `Registro de Ativação`).

### 4.2 Critical Gotcha: Target Slug Resolution Safeguard

In the MCP toolchain (`repository.py:128`), slug resolution employs `target.rstrip(".md")`. In Python, `rstrip(".md")` strips any character from the set `.` `m` `d` from the end of the string.

- Any target note slug ending in `d` or `m` (e.g., `middle-end`, `back-end`) will have its last letter truncated (becoming `middle-en`, `back-en`), resulting in broken reference audit failures!
- **Mandatory Safeguard**: Whenever referencing a target note whose slug ends in `d` or `m`, **always reference it by its 14-digit numeric ID alone** in the wikilink:

  ```markdown
  %% link-block

  - [[20260812170537]]: Subconjunto de otimização independente de máquina...
  - [[20260812170628]]: Subsistema de geração e escalonamento de código...
    %%
  ```

---

## Stage 5: Content Authoring & Pre-Flight Quality Verification

### 5.1 Invariant Structural Sequence (Definition Before Context)

Every note body must follow this expository order:

1. **Direct Self-Contained Definition**: Answer _"What is this?"_ in the opening sentence without citing utility, history, or consequences.
2. **Mandatory Decomposition**: Enumerate all structural components, actors, or phases before describing interactions.
3. **Internal Mechanism**: Detail how the components operate, communicate, and transform state.
4. **Context & Relations**: Only now discuss why it exists, historical motivation, performance trade-offs, and comparisons.

### 5.2 Analytical Neutrality

- **Banned Evaluative Words**: _importante, poderoso, robusto, eficiente, moderno, avançado, crucial, indispensável, transformador._
- Every claim must be grounded in measurable, countable, mathematical, or statutory facts.

### 5.3 Mermaid Syntax Rules

- All node text labels MUST be enclosed in double quotes: `NodeID["Label Text"]`.
- All edge labels MUST be enclosed in double quotes: `-->|"Edge Label"|`.

### 5.4 Backmatter Delimiter Standards

- `%% link-block` starting strictly on column 0, NO trailing `%%`.
- `%% glossary-block` starting strictly on column 0, NO trailing `%%`.
- Closing `%%` on column 0 on its own line.
- Every glossary entry must contain: `[[Termo]]: Definição formal em uma frase — cognitive peg ou metáfora mnemônica vívida.`
- **Zero emojis** anywhere in the file.
