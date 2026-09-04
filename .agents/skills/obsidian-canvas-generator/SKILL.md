---
name: obsidian-canvas-generator
description: Standard for designing and generating well-structured Obsidian Canvas (.canvas) files for learning, concept mapping, knowledge organization, and review boards. Covers the JSON Canvas 1.0 schema, node and edge design principles, a deterministic layout algorithm for overlap-free positioning, a canonical color convention for encoding state, four reusable patterns (MOC hub-and-spoke, labeled concept map, recall-state review board, presentation sequence), and anti-patterns to avoid. Use this skill any time a .canvas file is being generated, drafted, or restructured, whenever the user asks for a mind map, concept map, knowledge map, study board, or visual review board in Obsidian, or whenever producing JSON Canvas-spec output for any tool that consumes the format — even if the user just says "canvas" or "mapa mental" without further detail.
---

# Obsidian Canvas Generator

## Overview

A `.canvas` file is not a diagram export — it is data. Every node has an exact `x`, `y`, `width`, `height`, and every edge references node IDs directly. This skill treats canvas generation the way it should be treated: as a small layout-engine problem with a precise output schema, not as free-hand placement. The two failure modes to avoid are (1) producing an invalid or overlapping layout because coordinates were guessed rather than computed, and (2) producing a "correct" layout that is pedagogically useless — a mind map with unlabeled edges, duplicated note content, or color used as decoration instead of meaning.

Apply Part I to decide _what_ the canvas should express. Apply Part II and III to make sure the JSON is _valid and non-overlapping_. Apply Part IV to pick a _proven structure_ rather than inventing one from scratch. Check Part V before finishing.

---

## Table of Contents

**Part I — Design Principles**

1. Concept Map Over Mind Map — Label Every Relationship
2. One Hub, Many Spokes
3. Embed the Real Note, Never Duplicate Content
4. Color Encodes State, Not Decoration
5. Groups for Progressive Disclosure
6. Scope Discipline — One Canvas, One Purpose, One Lifespan

**Part II — JSON Canvas 1.0 Schema Reference**

**Part III — Deterministic Layout Algorithm**

**Part IV — Canonical Patterns**
A. MOC Hub-and-Spoke
B. Labeled Concept Map
C. Recall-State Review Board
D. Presentation Sequence

**Part V — Anti-Patterns**

**Workflow**

**Quick Reference Checklist**

---

## Part I — Design Principles

### 1. Concept Map Over Mind Map — Label Every Relationship

A mind map (central topic, radial branches, no edge semantics) is a brainstorming tool, not a learning tool. For anything meant to build or test understanding, every edge that connects two non-obvious concepts must carry a `label`: "causes," "contradicts," "is a special case of," "requires," "mitigates." An unlabeled edge is acceptable only for a pure hierarchy link (hub → direct child) where containment is the whole relationship. If you cannot name the relationship, that is a signal the two nodes should not be connected yet.

### 2. One Hub, Many Spokes

Every canvas needs exactly one node that answers "what is this canvas about" — a Map of Content (MOC) hub. Spokes radiate from it; spokes may cross-link to each other, but the hub must remain visually and topologically central (highest in-degree, placed at the structural root of the layout). A canvas with two or more competing hubs should be split into two canvases.

### 3. Embed the Real Note, Never Duplicate Content

When a concept already exists as a note in the vault, reference it with a `file` node pointing at the real path — never retype or paraphrase its content into a `text` node. Duplicated content forks from the source the moment either copy is edited, which silently breaks a Zettelkasten-style system where the note is supposed to be the single source of truth. Use a `text` node only for content that does not yet deserve its own permanent note: an in-progress explanation, a question, a scratch synthesis.

### 4. Color Encodes State, Not Decoration

Color is a data channel, not a palette choice. Use the canonical mapping in Part II consistently across every canvas you generate, so a color always means the same thing regardless of topic. Never assign colors cyclically ("node 1 = red, node 2 = orange, node 3 = yellow…") — that is decoration, and it actively misleads anyone scanning the canvas for meaning. If a canvas has no genuine state to encode (pure static reference structure), leave nodes uncolored rather than coloring them arbitrarily.

### 5. Groups for Progressive Disclosure

Use `group` nodes to cluster a sub-topic that the reader may want to collapse. A group node must fully contain the bounding boxes of its member nodes with padding on all sides (see Part III), and must appear earlier in the `nodes` array than its members, since z-index follows array order and a group rendered on top of its members would occlude them.

### 6. Scope Discipline — One Canvas, One Purpose, One Lifespan

A canvas is working memory, not permanent structure. Each canvas should correspond to one topic, one study session, or one review cycle — never an ever-growing omnibus board. When the material inside a canvas is consolidated into permanent notes, the canvas has done its job; archive it rather than continuing to append to it indefinitely.

---

## Part II — JSON Canvas 1.0 Schema Reference

A `.canvas` file is a single JSON object with two optional top-level arrays, `nodes` and `edges`. Both z-index-ordered: earlier array entries render below later ones.

### Generic node attributes (all node types)

| Field             | Required | Type        | Notes                                                                                                                       |
| ----------------- | -------- | ----------- | --------------------------------------------------------------------------------------------------------------------------- |
| `id`              | yes      | string      | Unique within the file. Use a short random hex string (e.g. 16 hex chars), matching the convention used by Obsidian itself. |
| `type`            | yes      | string      | One of `text`, `file`, `link`, `group`.                                                                                     |
| `x`, `y`          | yes      | integer     | Top-left position, in pixels. Origin is arbitrary — pick `(0,0)` for the hub and lay everything out relative to it.         |
| `width`, `height` | yes      | integer     | Node bounding box, in pixels.                                                                                               |
| `color`           | no       | canvasColor | See color convention below.                                                                                                 |

### Per-type attributes

- **`text`** — `text` (required, string): Markdown content.
- **`file`** — `file` (required, string): vault-relative path. `subpath` (optional, string): heading or block reference, always starting with `#`.
- **`link`** — `url` (required, string).
- **`group`** — `label` (optional, string): group title. `background` / `backgroundStyle` (optional): rarely needed for study canvases, skip unless asked.

### Edge attributes

| Field                | Required | Notes                                                                                                                                                 |
| -------------------- | -------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`                 | yes      | Unique string.                                                                                                                                        |
| `fromNode`, `toNode` | yes      | Must match an existing node `id`.                                                                                                                     |
| `fromSide`, `toSide` | no       | `top` \| `right` \| `bottom` \| `left`. Always set these explicitly for anything but a trivial two-node canvas — see Part III for how to choose them. |
| `fromEnd`            | no       | `none` \| `arrow`. Defaults to `none`.                                                                                                                |
| `toEnd`              | no       | `none` \| `arrow`. Defaults to `arrow`. Leave at default for directional relationships; set both ends to `none` for a neutral association.            |
| `color`              | no       | canvasColor.                                                                                                                                          |
| `label`              | no       | string. Required whenever Principle 1 applies.                                                                                                        |

### Color convention

The spec deliberately leaves the six presets semantically undefined so apps can brand them. For every canvas generated under this skill, use this fixed mapping so meaning stays consistent across canvases and over time:

| Preset | Color  | Canonical meaning                                                 |
| ------ | ------ | ----------------------------------------------------------------- |
| `"1"`  | red    | Blocked / contradicted / known gap                                |
| `"2"`  | orange | Actively reviewing (surfacing in spaced repetition)               |
| `"3"`  | yellow | Needs attention / low confidence, not yet scheduled for review    |
| `"4"`  | green  | Mastered / retired from active review                             |
| `"5"`  | cyan   | Reference / embedded live note (not a status, a node-kind marker) |
| `"6"`  | purple | Hub / index / MOC node                                            |

Never use more than this fixed set within one canvas. If a node's state doesn't fit one of these, it is uncolored — do not invent a seventh meaning.

---

## Part III — Deterministic Layout Algorithm

The goal is a layout with zero overlapping bounding boxes and no edge line passing through an unrelated node's rectangle, computed from the content — not guessed.

### 1. Estimate node size from content

- **Text node width**: `min(420, max(180, longest_line_chars * 7))`. Height: count wrapped lines at that width (roughly `width / 7` chars per line) and use `40 + lines * 22`, with a floor of `100`.
- **File node**: default to `320 × 360` so an embedded note preview is actually legible. Widen to `400 × 480` for a note the reader is meant to read in place rather than just reference.
- **Link node**: `280 × 80` — these only need to show a title.
- **Group node**: computed _after_ its members are placed (see step 4), never assumed up front.

### 2. Lay out in tiers (BFS from the hub)

1. Place the hub at `(0, 0)`.
2. Tier 1 = direct spokes. Distribute them horizontally, centered under the hub, each separated by a minimum **60px gap**. Vertical offset from the hub: hub `height + 100px`.
3. Tier 2+ = each node's children, distributed the same way under their own parent, offset `parent_tier_max_height + 100px` further down.
4. For a `group`, after placing all its members, set the group's `x`/`y` to `min(member.x) - 40`, and `width`/`height` to span `max(member.x + member.width) - group.x + 40` (same for height). Insert the group node into the `nodes` array _before_ any of its members.

### 3. Resolve collisions

Before finalizing a node's position, check its bounding box (expanded by the 60px gap on all sides) against every already-placed node at the same tier. If two boxes would overlap on the x-axis, shift the later one right by `overlap_width + 60`, then re-center the whole tier under its parent so the layout doesn't drift asymmetrically.

### 4. Choose edge sides deliberately

Don't leave `fromSide`/`toSide` unset once a canvas has more than 3–4 nodes — the renderer's automatic routing starts crossing through unrelated boxes. Rule of thumb:

- Parent-to-child in a vertical hierarchy: `fromSide: "bottom"` on the parent, `toSide: "top"` on the child.
- Lateral cross-links (same tier, or non-hierarchical association): `fromSide`/`toSide` of `"left"`/`"right"`, whichever side actually faces the target — never route a lateral edge through the tier above or below.
- A line from A to B must not cross a third node's rectangle. If a straight edge between the computed centers would cross another box, that's a sign the two tiers need more vertical separation (increase the 100px gap in step 2) rather than a sign to curve the edge — JSON Canvas edges are straight/orthogonal by the renderer, not something you control point-by-point.

---

## Part IV — Canonical Patterns

### A. MOC Hub-and-Spoke

Use when the goal is a topic overview linking out to existing permanent notes. One hub, direct spokes color-coded by review state (Part II), at least one spoke embedding a real file node (Principle 3).

```json
{
  "nodes": [
    {
      "id": "hub0000000000001",
      "type": "text",
      "x": 0,
      "y": 0,
      "width": 260,
      "height": 90,
      "color": "6",
      "text": "# Topic MOC\nCentral index for this subject."
    },
    {
      "id": "spoke000000000a",
      "type": "text",
      "x": -320,
      "y": 190,
      "width": 220,
      "height": 70,
      "color": "4",
      "text": "Concept A — mastered"
    },
    {
      "id": "spoke000000000b",
      "type": "text",
      "x": -50,
      "y": 190,
      "width": 220,
      "height": 70,
      "color": "2",
      "text": "Concept B — reviewing"
    },
    {
      "id": "spoke000000000c",
      "type": "text",
      "x": 220,
      "y": 190,
      "width": 220,
      "height": 70,
      "color": "3",
      "text": "Concept C — needs attention"
    },
    {
      "id": "note00000000001",
      "type": "file",
      "x": -320,
      "y": 360,
      "width": 320,
      "height": 360,
      "color": "5",
      "file": "Zettelkasten/Concept A.md"
    }
  ],
  "edges": [
    {
      "id": "e1",
      "fromNode": "hub0000000000001",
      "fromSide": "bottom",
      "toNode": "spoke000000000a",
      "toSide": "top"
    },
    {
      "id": "e2",
      "fromNode": "hub0000000000001",
      "fromSide": "bottom",
      "toNode": "spoke000000000b",
      "toSide": "top"
    },
    {
      "id": "e3",
      "fromNode": "hub0000000000001",
      "fromSide": "bottom",
      "toNode": "spoke000000000c",
      "toSide": "top"
    },
    {
      "id": "e4",
      "fromNode": "spoke000000000a",
      "fromSide": "bottom",
      "toNode": "note00000000001",
      "toSide": "top"
    }
  ]
}
```

### B. Labeled Concept Map

Same layout mechanics as A, but spokes cross-link to each other with lateral edges, and every cross-link carries a `label` per Principle 1 (e.g. `"label": "requires"`, `"label": "contradicts"`). Do not add a labeled edge between the hub and a direct child — that relationship is containment and doesn't need a label; reserve labels for the non-obvious relationships between spokes.

### C. Recall-State Review Board

Use when the canvas itself should function as a review dashboard mirroring spaced-repetition state. Structure as three or four `group` nodes side by side — "New," "Reviewing," "Mastered" — each containing the concept nodes currently in that state, colored to match (Part II colors `3`/`2`/`4`). This is a kanban read on the same color convention, not a new one: moving a card between columns during a review session should also mean recoloring it, keeping the visual state and the actual state in sync.

```json
{
  "nodes": [
    {
      "id": "col00000000new1",
      "type": "group",
      "x": -40,
      "y": -40,
      "width": 300,
      "height": 400,
      "label": "New"
    },
    {
      "id": "col00000000rev1",
      "type": "group",
      "x": 320,
      "y": -40,
      "width": 300,
      "height": 400,
      "label": "Reviewing"
    },
    {
      "id": "col00000000mas1",
      "type": "group",
      "x": 680,
      "y": -40,
      "width": 300,
      "height": 400,
      "label": "Mastered"
    },
    {
      "id": "card0000000001",
      "type": "text",
      "x": 0,
      "y": 20,
      "width": 220,
      "height": 70,
      "color": "3",
      "text": "Concept D"
    },
    {
      "id": "card0000000002",
      "type": "text",
      "x": 360,
      "y": 20,
      "width": 220,
      "height": 70,
      "color": "2",
      "text": "Concept E"
    }
  ],
  "edges": []
}
```

### D. Presentation Sequence

Use when the canvas will be walked through node-by-node (e.g. with the Advanced Canvas presentation mode, or simply by following edges in reading order) for self-testing. Chain nodes in a single directional path — hub → step 1 → step 2 → step 3 — with every edge's default `toEnd: "arrow"` left in place so the direction of travel is unambiguous, and no lateral cross-links, since a presentation sequence should have exactly one path through it.

---

## Part V — Anti-Patterns

- **Retyped content.** A `text` node containing a paraphrase of a note that already exists in the vault, instead of a `file` node pointing at it. Breaks single-source-of-truth the moment either version is edited.
- **Rainbow coloring.** Colors assigned in sequence (1, 2, 3, 4…) with no relation to the fixed convention in Part II. If asked "what does the color mean" and the honest answer is "nothing, it's just node 3," the canvas needs recoloring.
- **Guessed coordinates.** Placing nodes at round numbers (`x: 100, 200, 300...`) without checking bounding-box math from Part III. This is exactly how boxes end up overlapping or edges end up slicing through unrelated nodes.
- **Group node z-index errors.** A `group` node placed _after_ its members in the `nodes` array, causing it to render on top and hide them.
- **Unlabeled cross-links.** A lateral edge between two non-hierarchically-related concepts with no `label`, leaving the relationship to guesswork.
- **One mega-canvas.** A single ever-growing `.canvas` file mixing multiple unrelated topics and study sessions instead of one canvas per scope (Principle 6).
- **Oversized text nodes.** A single `text` node holding several paragraphs of unrelated ideas crammed into one box because splitting felt like more work — split into multiple atomic nodes with their own edges instead; that's the whole point of a canvas over a linear document.

---

## Workflow

When asked to generate or restructure a canvas:

1. **Identify the pattern** from Part IV that matches the request (hub-and-spoke overview, concept map, review board, presentation sequence). If ambiguous, default to A (MOC Hub-and-Spoke) — it composes cleanly into the others later.
2. **Gather the nodes' content** — from the conversation, from vault notes the user references, or by asking briefly if the topic is unspecified. Prefer `file` nodes over `text` nodes wherever a real note already exists (Principle 3).
3. **Assign IDs** — short unique hex strings, one per node and edge.
4. **Compute the layout** using Part III: estimate sizes, place tier by tier, resolve collisions, choose edge sides deliberately.
5. **Apply the color convention** from Part II — never invent ad hoc colors.
6. **Validate before writing**: every edge's `fromNode`/`toNode` resolves to a real node `id`; every group's bounding box fully contains its members with padding; no two node boxes overlap; group nodes precede their members in the array.
7. **Write the `.canvas` file** and briefly describe the structure produced in prose — don't paste the full JSON into the chat unless the user asks to see it.

---

## Quick Reference Checklist

**Design**

- [ ] Exactly one hub node; every other node is reachable from it
- [ ] Every non-hierarchical edge carries a relationship `label`
- [ ] Concepts that already have permanent notes are `file` nodes, not retyped `text`
- [ ] Colors follow the fixed convention in Part II — no cyclic/decorative coloring
- [ ] Groups used for anything the reader would want to collapse

**Schema validity**

- [ ] Every node has `id`, `type`, `x`, `y`, `width`, `height`
- [ ] Every edge's `fromNode`/`toNode` matches a real node `id`
- [ ] Group nodes appear before their members in the `nodes` array
- [ ] Group bounding boxes fully contain their members with padding

**Layout**

- [ ] Node sizes computed from content length, not guessed
- [ ] No two bounding boxes overlap (60px minimum gap enforced)
- [ ] `fromSide`/`toSide` set explicitly on any canvas with more than a few nodes
- [ ] No edge line crosses an unrelated node's rectangle

**Scope**

- [ ] Canvas covers one topic or one session, not an open-ended accumulation
