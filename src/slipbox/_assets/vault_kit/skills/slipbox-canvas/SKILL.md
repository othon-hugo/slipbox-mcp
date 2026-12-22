---
name: slipbox-canvas
description: Master standard and authoring guide for designing and generating well-structured Obsidian Canvas (.canvas) topic maps and visual knowledge graphs in the Slipbox maps/ directory. Covers integration with the Slipbox MCP create_canvas tool, vault-relative note embedding (notes/ and inbox/), deterministic layout mathematics, canonical 6-color state convention, four reusable Slipbox patterns (Topic MOC, Concept Pipeline, Taxonomy Hierarchy, Knowledge Gap Board), relationship edge labeling from wikilink backmatter, and pre-flight layout validation.
---

# Slipbox Canvas

## Overview

In a Slipbox knowledge system, an Obsidian Canvas (`maps/*.canvas`) is not an informal whiteboard or a random collection of sticky notes—it is a **structured topological projection of the knowledge graph**. It serves as a **Topic Map of Content (MOC)**, an **architectural pipeline**, or a **conceptual taxonomy** that makes relationships, hierarchies, and knowledge dependencies visually navigable.

A `.canvas` file is pure data: every node has exact coordinates (`x`, `y`, `width`, `height`), and every edge explicitly connects node IDs. This skill treats canvas generation as a **deterministic layout-engine problem with semantic knowledge-graph constraints**.

### The Two Major Failure Modes to Avoid

1. **Geometric Incompetence**: Overlapping bounding boxes, edges slicing through unrelated cards, or misplaced group containers caused by guessing coordinates instead of computing layout mathematics.
2. **Pedagogical Inutility**: Producing a visually neat but intellectually useless "mind map"—unlabeled edges, retyped note text duplicating vault notes, non-existent file paths, or rainbow coloring used as decoration rather than data encoding.

## Table of Contents

- **Part I — Slipbox Canvas Design Principles**
  1. Semantic Edges Derived from Vault Wikilinks
  2. One Central MOC Hub Per Map
  3. Embed Real Vault Notes (`notes/` and `inbox/`), Never Duplicate Text
  4. Canonical 6-Color State Encoding
  5. Groups for Thematic Clustering & Progressive Disclosure
  6. Scope Discipline — One Domain, One Lifespan
- **Part II — JSON Canvas 1.0 Specification & Vault Integration**
- **Part III — Deterministic Layout Algorithm & Coordinate Mathematics**
- **Part IV — Canonical Slipbox Canvas Patterns**
  - Pattern A: Topic Map of Content (MOC)
  - Pattern B: Linear Pipeline & Execution Flow
  - Pattern C: Hierarchical Taxonomy & Classification Map
  - Pattern D: Knowledge Gap & Vault Synthesis Board
- **Part V — Slipbox MCP Tooling Workflow (`create_canvas`)**
- **Part VI — Anti-Patterns to Avoid**
- **Part VII — Scenarios: Good vs. Bad LLM Actions**
- **Part VIII — Pre-Flight Canvas Verification Checklist**

## Part I — Slipbox Canvas Design Principles

### 1. Semantic Edges Derived from Vault Wikilinks

A mind map with radial unlabeled spokes is a brainstorming scratchpad, not a knowledge tool. In the Slipbox, every edge connecting two concepts must carry a descriptive `label`: `"requires"`, `"specializes"`, `"contradicts"`, `"implements"`, `"is a type of"`, `"mitigates"`.

Whenever building a canvas from existing vault notes, inspect the notes' `%% link-block` sections and translate the documented conceptual relationships directly into edge labels. An unlabeled edge is permitted only for direct hierarchical parent-to-child structural containment where containment itself is the entire relationship.

### 2. One Central MOC Hub Per Map

Every canvas requires exactly one node that answers: _"What subject does this map synthesize?"_—the Topic Map of Content (MOC) hub. The hub anchors the visual center or structural root (highest in-degree, placed at the top or center of the canvas). A canvas with two or more competing hubs must be split into separate focused maps.

### 3. Embed Real Vault Notes (`notes/` and `inbox/`), Never Duplicate Text

When a concept already exists as an atomic note in the vault, reference it with a `file` node pointing to its real vault-relative path:

- Permanent notes: `"file": "notes/YYYYMMDDHHMMSS.slug.md"`
- Fleeting/inbox notes: `"file": "inbox/YYYYMMDDHHMMSS.slug.md"`

**Strict Rule**: Never paraphrase or retype a note's body into a canvas `text` node. Duplicating note prose forks content away from the single source of truth. Reserve `text` nodes strictly for:

- The central MOC title/overview card
- Sub-domain section headers
- Synthesis questions or connective observations
- Uncreated/placeholder concept cards awaiting atomic note authoring

### 4. Canonical 6-Color State Encoding

Color is an analytical data channel, not a decorative palette. Never assign colors arbitrarily or sequentially. Use this canonical Slipbox mapping across all canvases:

| Preset | Color      | Semantic Meaning in Slipbox                                               |
| :----- | :--------- | :------------------------------------------------------------------------ |
| `"1"`  | **Red**    | Blocked / Contradiction / Open Problem / Missing Concept / Knowledge Gap  |
| `"2"`  | **Orange** | Fleeting Note from `inbox/` / Actively reviewing / Pending promotion      |
| `"3"`  | **Yellow** | Caveat / Boundary Condition / Warning / Low Confidence / Prerequisite     |
| `"4"`  | **Green**  | Permanent Note from `notes/` / Mastered Concept / Validated Knowledge     |
| `"5"`  | **Cyan**   | Implementation / Concrete Tool / Case Law / Code Artifact / External Spec |
| `"6"`  | **Purple** | MOC Topic Hub / Conceptual Anchor / Meta-Structure                        |

If a node represents a neutral reference without specific review or ontological status, leave `color` unset (`null`). Never invent ad-hoc color meanings.

### 5. Groups for Thematic Clustering & Progressive Disclosure

Use `group` nodes to cluster sub-domains, modules, or jurisdictional branches (e.g., "Administração Direta" vs. "Administração Indireta", or "Front-End Compiler" vs. "Back-End Optimizer").

**Z-Index Invariant**: A group node must appear **earlier in the `nodes` array than any of its member nodes**. In JSON Canvas, earlier array entries render behind later entries. Placing a group after its members causes the group container to render on top of the cards, occluding them.

### 6. Scope Discipline — One Domain, One Lifespan

A canvas represents a focused cognitive synthesis, not an omnibus encyclopedia. Keep canvases scoped to a cohesive topic, study domain, or system pipeline. If a canvas approaches 25+ nodes, decompose it into sub-topic canvases interconnected via file links.

## Part II — JSON Canvas 1.0 Specification & Vault Integration

A `.canvas` file is a UTF-8 JSON document structured as:

```json
{
  "nodes": [],
  "edges": [],
  "metadata": {
    "title": "Canvas Title",
    "language": "pt",
    "tags": ["domain", "sub-discipline"]
  }
}
```

### 1. Generic Node Schema

Every node in the `nodes` array requires these core attributes:

| Field    | Type      | Required | Notes                                                           |
| :------- | :-------- | :------- | :-------------------------------------------------------------- |
| `id`     | `string`  | Yes      | Unique 16-character hex identifier (e.g. `"a1b2c3d4e5f67890"`). |
| `type`   | `string`  | Yes      | One of `"file"`, `"text"`, `"link"`, `"group"`.                 |
| `x`      | `integer` | Yes      | Horizontal coordinate in pixels (left boundary).                |
| `y`      | `integer` | Yes      | Vertical coordinate in pixels (top boundary).                   |
| `width`  | `integer` | Yes      | Bounding box width in pixels.                                   |
| `height` | `integer` | Yes      | Bounding box height in pixels.                                  |
| `color`  | `string`  | No       | One of the 6 canonical color presets (`"1"` to `"6"`).          |

### 2. Node Type Specifics

- **`file` node**:
  - `file`: Required `string`. Vault-relative path: `"notes/YYYYMMDDHHMMSS.slug.md"` or `"inbox/YYYYMMDDHHMMSS.slug.md"`.
  - `subpath`: Optional `string`. Heading anchor (e.g., `"#Estrutura Interna"`).
- **`text` node**:
  - `text`: Required `string`. Markdown formatted content.
- **`group` node**:
  - `label`: Required `string`. Title of the cluster container.
  - Must precede its member nodes in the `nodes` array.
- **`link` node**:
  - `url`: Required `string`. External web resource link.

### 3. Edge Schema

Every edge in the `edges` array connects two existing nodes:

| Field      | Type     | Required | Notes                                                               |
| :--------- | :------- | :------- | :------------------------------------------------------------------ |
| `id`       | `string` | Yes      | Unique 16-character hex identifier.                                 |
| `fromNode` | `string` | Yes      | Matches `id` of source node.                                        |
| `toNode`   | `string` | Yes      | Matches `id` of target node.                                        |
| `fromSide` | `string` | No       | `"top"` \| `"right"` \| `"bottom"` \| `"left"`. Set explicitly.     |
| `toSide`   | `string` | No       | `"top"` \| `"right"` \| `"bottom"` \| `"left"`. Set explicitly.     |
| `fromEnd`  | `string` | No       | `"none"` \| `"arrow"`. Default is `"none"`.                         |
| `toEnd`    | `string` | No       | `"none"` \| `"arrow"`. Default is `"arrow"`.                        |
| `label`    | `string` | No       | Semantic relationship string. Mandatory for non-hierarchical links. |
| `color`    | `string` | No       | Canonical color preset matching connection state.                   |

## Part III — Deterministic Layout Algorithm & Coordinate Mathematics

Never guess coordinates (`x: 100`, `x: 200`). Compute all coordinates mathematically based on content dimensions and tier boundaries.

```mermaid
flowchart TD
    A["Step 1: Size Nodes by Type & Content"] --> B["Step 2: Assign Tiers via Graph Hierarchy"]
    B --> C["Step 3: Compute Tier Spacing & Offsets"]
    C --> D["Step 4: Resolve Collisions & Center Symmetrically"]
    D --> E["Step 5: Compute Group Bounding Boxes"]
    E --> F["Step 6: Route Explicit Edge Sides"]
```

### 1. Dimension Standard Table

| Node Type                        | Standard Width | Standard Height | Sizing Formula / Rationale                                     |
| :------------------------------- | :------------- | :-------------- | :------------------------------------------------------------- |
| **MOC Hub Card (`text`)**        | `300px`        | `120px`         | Holds `# Title` and 1-2 sentence orientation summary.          |
| **Permanent Note Card (`file`)** | `360px`        | `360px`         | Default legible card previewing note header and opening prose. |
| **Deep Reading Card (`file`)**   | `440px`        | `480px`         | Expanded card for reading complete mechanisms in-place.        |
| **Concept / Text Card (`text`)** | `260px`        | `140px`         | Compact cards for definitions, synthesis, or open questions.   |
| **External Link Card (`link`)**  | `280px`        | `90px`          | Displays title, favicon, and external URL.                     |

### 2. Grid & Gap Standard

- **Horizontal Gap ($G_x$)**: Minimum `80px` between adjacent cards on the same tier. Use `120px` when lateral edges run between cards.
- **Vertical Gap ($G_y$)**: Minimum `120px` between parent tier bottom and child tier top.
- **Group Container Padding ($P_g$)**: `50px` on all four sides around the union of member bounding boxes.

### 3. Tree / Tier Layout Algorithm (Top-to-Bottom)

1. **Place Hub**: Place central MOC Hub at `(x=0, y=0)`.
2. **Tier 1 (Direct Branches / Spoke Groups)**:
   - Calculate total width of Tier 1: $W_{	ext{total}} = \sum w_i + (N - 1) 	imes G_x$.
   - Starting $X_0 = -rac{W_{	ext{total}}}{2} + rac{w_0}{2}$.
   - Vertical $Y_1 = H_{	ext{hub}} + G_y = 120 + 120 = 240$.
3. **Tier 2+ (Sub-concepts / Specialized Notes)**:
   - Center children symmetrically beneath their specific parent node whenever possible.
   - If children of adjacent parents collide horizontally, shift the right subtree rightward by $(	ext{overlap} + G_x)$ and re-center the root.

### 4. Group Bounding Box Formula

After positioning all member nodes of group $k$:
$$ ext{group.x} = \min*{i \in k}(x_i) - P_g$$
$$ ext{group.y} = \min*{i \in k}(y*i) - (P_g + 20) \quad ext{(extra top room for group label)}$$
$$ ext{group.width} = \max*{i \in k}(x*i + w_i) - ext{group.x} + P_g$$
$$ ext{group.height} = \max*{i \in k}(y_i + h_i) - ext{group.y} + P_g$$

### 5. Explicit Edge Side Routing

Never leave `fromSide` and `toSide` to automatic browser heuristics on complex maps:

- **Hierarchical Top-to-Bottom**: Source `fromSide: "bottom"` $
ightarrow$ Target `toSide: "top"`.
- **Hierarchical Left-to-Right**: Source `fromSide: "right"` $
ightarrow$ Target `toSide: "left"`.
- **Lateral Association (Same Tier)**: If source is left of target: Source `fromSide: "right"` $
ightarrow$ Target `toSide: "left"`. If source is right of target: Source `fromSide: "left"` $
ightarrow$ Target `toSide: "right"`.
- **Cross-Tier Avoidance**: If connecting a node in Tier 1 to Tier 3, ensure the edge routes through open horizontal corridors without intersecting Tier 2 node bounding boxes.

## Part IV — Canonical Slipbox Canvas Patterns

### Pattern A: Topic Map of Content (MOC)

The standard pattern for visualizing a conceptual cluster in the vault. Connects a central purple MOC Hub to thematic group clusters containing real permanent notes and labeled cross-links.

```json
{
  "nodes": [
    {
      "id": "grp0000000000001",
      "type": "group",
      "x": -460,
      "y": 200,
      "width": 860,
      "height": 480,
      "label": "Fundamentos da Estrutura Estatal"
    },
    {
      "id": "hub0000000000001",
      "type": "text",
      "x": -150,
      "y": 0,
      "width": 300,
      "height": 120,
      "color": "6",
      "text": "# Teoria Geral do Estado\nMapa de conteúdo estruturante conectando elementos, soberania e personalização jurídica."
    },
    {
      "id": "note000000000001",
      "type": "file",
      "file": "notes/20260530121554.estado.md",
      "x": -410,
      "y": 270,
      "width": 360,
      "height": 360,
      "color": "4"
    },
    {
      "id": "note000000000002",
      "type": "file",
      "file": "notes/20260530123355.pessoa-jurídica-de-direito-público.md",
      "x": 0,
      "y": 270,
      "width": 360,
      "height": 360,
      "color": "4"
    },
    {
      "id": "note000000000003",
      "type": "text",
      "x": 450,
      "y": 270,
      "width": 260,
      "height": 140,
      "color": "1",
      "text": "### [[Soberania Estatal]]\n*Nota atômica pendente de formalização.*\nAtributo essencial do poder supremo."
    }
  ],
  "edges": [
    {
      "id": "e100000000000001",
      "fromNode": "hub0000000000001",
      "fromSide": "bottom",
      "toNode": "note000000000001",
      "toSide": "top"
    },
    {
      "id": "e100000000000002",
      "fromNode": "note000000000001",
      "fromSide": "right",
      "toNode": "note000000000002",
      "toSide": "left",
      "label": "atua juridicamente como"
    },
    {
      "id": "e100000000000003",
      "fromNode": "note000000000001",
      "fromSide": "right",
      "toNode": "note000000000003",
      "toSide": "left",
      "label": "fundamentado na"
    }
  ],
  "metadata": {
    "title": "Teoria Geral do Estado",
    "language": "pt",
    "tags": ["direito-constitucional", "teoria-do-estado", "mapa"]
  }
}
```

### Pattern B: Linear Pipeline & Execution Flow

Used for processes, lifecycle transitions, compilation pipelines, or procedural workflows. Arranged horizontally or vertically with strict directional arrows.

```json
{
  "nodes": [
    {
      "id": "pipe000000000001",
      "type": "file",
      "file": "notes/20260812170039.pipeline-de-compilacao.md",
      "x": -450,
      "y": 0,
      "width": 360,
      "height": 340,
      "color": "4"
    },
    {
      "id": "pipe000000000002",
      "type": "file",
      "file": "notes/20260812134714.compilador.md",
      "x": 0,
      "y": 0,
      "width": 360,
      "height": 340,
      "color": "4"
    },
    {
      "id": "pipe000000000003",
      "type": "text",
      "x": 450,
      "y": 0,
      "width": 260,
      "height": 160,
      "color": "5",
      "text": "### Código Objeto & Binário\nEmissão final do código de máquina montado ou bytecode."
    }
  ],
  "edges": [
    {
      "id": "edge_pipe_000001",
      "fromNode": "pipe000000000001",
      "fromSide": "right",
      "toNode": "pipe000000000002",
      "toSide": "left",
      "label": "executado por"
    },
    {
      "id": "edge_pipe_000002",
      "fromNode": "pipe000000000002",
      "fromSide": "right",
      "toNode": "pipe000000000003",
      "toSide": "left",
      "label": "emite artefato"
    }
  ],
  "metadata": {
    "title": "Pipeline de Compilação",
    "language": "pt",
    "tags": ["compiladores", "sistemas", "pipeline"]
  }
}
```

### Pattern C: Hierarchical Taxonomy & Classification Map

Used to classify a conceptual family into sub-types, species, or architectural models (e.g., Database Paradigms, Normative Acts, or Sampling Techniques).

- Structural Root at Top (`y=0`).
- Category Bins / Groups in Middle Tier (`y=200`).
- Individual Atomic Leaf Notes in Bottom Tier (`y=350`).

### Pattern D: Knowledge Gap & Vault Synthesis Board

Used for visual research review and study planning. Compares:

- **Green Cards (`"4"`)**: Validated permanent notes in `notes/`.
- **Orange Cards (`"2"`)**: Fleeting drafts in `inbox/` awaiting expansion and review.
- **Red Cards (`"1"`)**: Missing concepts identified in `link-block` wikilinks that need to be created.

## Part V — Slipbox MCP Tooling Workflow (`create_canvas`)

When operating in a vault served by a configured Slipbox MCP server (check the vault's `AGENTS.md` for the registered server name if multiple Slipbox servers are connected), always delegate canvas file creation to the MCP tool:

### 1. Tool Call: `create_canvas`

```json
{
  "title": "Arquitetura de Bancos de Dados",
  "slug": "arquitetura-de-bancos-de-dados",
  "nodes": [
    {
      "id": "node100000000001",
      "type": "text",
      "text": "# Paradigmas de Bancos de Dados\nVisão sinóptica dos modelos relacionais, colunares e não-relacionais.",
      "x": 0,
      "y": 0,
      "width": 300,
      "height": 120,
      "color": "6"
    },
    {
      "id": "node100000000002",
      "type": "file",
      "file": "notes/20260606182834.modelo-de-banco-de-dados-relacional.md",
      "x": -200,
      "y": 240,
      "width": 360,
      "height": 360,
      "color": "4"
    }
  ],
  "edges": [
    {
      "id": "edge100000000001",
      "fromNode": "node100000000001",
      "fromSide": "bottom",
      "toNode": "node100000000002",
      "toSide": "top",
      "label": "paradigma canônico"
    }
  ],
  "tags": ["banco-de-dados", "arquitetura", "mapa"],
  "language": "pt"
}
```

### 2. Benefits of MCP Creation

- Automatically assigns slug and paths inside `maps/`.
- Validates node structure, coordinates, and edge connections.
- Injects canonical `metadata` dictionary into the JSON payload.
- Automatically synchronizes with SQLite projector (`.slipbox.db`) so the canvas is searchable via `search_notes` and traceable in vault stats.

### 3. Direct File Creation (Fallback Mode B)

If writing directly to disk without MCP:

1. Destination path must be strictly `maps/<timestamp_id>.<slug>.canvas` (or `maps/<slug>.canvas`).
2. Format as valid JSON Canvas 1.0 with top-level `"nodes"`, `"edges"`, and `"metadata"`.
3. Verify file permissions and validate JSON syntax before completion.

## Part VI — Anti-Patterns to Avoid

| Anti-Pattern                                                   | Why It Breaks the Slipbox                                                                         | Correct Approach                                                |
| :------------------------------------------------------------- | :------------------------------------------------------------------------------------------------ | :-------------------------------------------------------------- |
| **Fake / Loose File Paths** (`"file": "Zettelkasten/Note.md"`) | Obsidian cannot find the note; link breaks. In Slipbox, all notes live in `notes/` or `inbox/`.   | Use exact relative paths: `"notes/20260530121554.estado.md"`.   |
| **Retyped Note Content**                                       | Paraphrasing notes into text cards forks content and breaks the single-source-of-truth principle. | Embed real note with `"type": "file"`.                          |
| **Rainbow / Cyclic Coloring**                                  | Assigning arbitrary colors (1, 2, 3...) turns analytical state into visual noise.                 | Follow Part I canonical 6-color convention strictly.            |
| **Guessed Coordinates**                                        | Leads to overlapping cards, invisible cards, and edges cutting through cards.                     | Apply Part III math formulas and bounding-box gap rules.        |
| **Group Z-Index Occlusion**                                    | Placing a `group` node after member cards renders the container on top, hiding text.              | Group nodes **must precede** member cards in the `nodes` array. |
| **Unlabeled Cross-Links**                                      | Mind-map radial lines leave relationship semantics to guesswork.                                  | Add descriptive `label` on every lateral or cross-topic edge.   |
| **The Omnipresent Mega-Canvas**                                | 100+ cards spanning multiple unrelated fields in one massive canvas.                              | Decompose into modular topic MOCs connected by links.           |

## Part VII — Scenarios: Good vs. Bad LLM Actions

### Scenario 1: Topic Map Request for Existing Vault Notes

- **User Prompt**: _"Create a concept map in maps/ covering State, Government, and Public Legal Entities."_
- **Bad LLM Action**:
  The agent outputs a canvas containing generic text boxes with loose definitions typed out in markdown (`"text": "O Estado é..."`), without checking if the notes already exist in the vault.
- **Good LLM Action**:
  1. Searches the vault using `search_notes` and finds existing canonical notes:
     - `notes/20260530121554.estado.md`
     - `notes/20260530122128.governo.md`
     - `notes/20260530123355.pessoa-jurídica-de-direito-público.md`
  2. Inspects their `%% link-block` sections to identify documented conceptual links.
  3. Constructs a JSON Canvas using `create_canvas`:
     - Creates a central purple MOC Hub (`"6"`).
     - Embeds the notes as real `file` nodes with green color (`"4"`).
     - Connects them with labeled edges matching their legal doctrine: `"institui e subordina"`, `"personaliza-se como"`.

### Scenario 2: Request for an Ambiguous Mind Map

- **User Prompt**: _"Make a mind map for compiler architecture."_
- **Bad LLM Action**:
  Generates a radial spider diagram with 10 unlabeled edges branching outward from a center node, placing cards at guessed coordinates (`x: 100, y: 100`, `x: 200, y: 200`), resulting in overlapping text boxes.
- **Good LLM Action**:
  > _"Rather than an unstructured radial mind map, I will construct a structured Pipeline and Architectural Map of Content for Compiler Design._
  >
  > _It will feature:_
  >
  > - _A central purple MOC Hub card._
  > - _An execution pipeline connecting Frontend Analysis (Lexer, Parser, Semantic Analyzer) to Intermediate Representation (IR) and Backend Codegen._
  > - _Embedded file nodes for existing notes in `notes/`._
  > - _Strictly labeled directional edges (`"emite tokens para"`, `"constrói AST para"`)._
  >   The agent then computes bounding-box positions and invokes `create_canvas`.

## Part VIII — Pre-Flight Canvas Verification Checklist

Before calling `create_canvas` or finalizing any `.canvas` file, verify every item:

- [ ] **Single MOC Hub**: Does the canvas have exactly one central hub anchoring the visual structure?
- [ ] **Real Note Paths**: Do all `file` nodes point to valid vault paths (`notes/<id>.<slug>.md` or `inbox/<id>.<slug>.md`) rather than loose or foreign paths?
- [ ] **No Content Duplication**: Are existing vault notes embedded as `file` nodes rather than copied into `text` nodes?
- [ ] **Semantic Edge Labels**: Does every non-hierarchical edge carry a substantive relationship label?
- [ ] **Canonical Color Discipline**: Do all colored nodes follow the 6-color standard (`"1"` red to `"6"` purple) with zero decorative coloring?
- [ ] **Z-Index Validation**: Do all `group` nodes appear **before** their member cards in the `nodes` array?
- [ ] **Group Bounding Box Coverage**: Do group containers span all member cards with at least `40px` padding on all sides?
- [ ] **No Overlapping Bounding Boxes**: Are all adjacent cards separated by at least `80px` horizontally and `120px` vertically?
- [ ] **Explicit Edge Sides**: Are `fromSide` and `toSide` explicitly defined for all connections?
- [ ] **MCP Delivery**: Was the canvas persisted using `create_canvas` or written directly into `maps/`?
