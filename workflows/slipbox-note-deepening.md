---
name: slipbox-note-deepening
description: Workflow for diagnosing shallow or vague notes, conducting autonomous technical research, executing the hybrid Socratic/Grill-Me interview protocol, and structuring deep permanent notes.
---

# Workflow: Note Deepening & Socratic Qualification

## Overview

This workflow governs how agents identify shallow, teleological, or incomplete notes, perform autonomous technical research, and engage the user through a hybrid Socratic interview protocol to produce permanent reference-grade notes.

---

## Stage 1: Shallow Note Diagnostics

An agent must flag a note as **shallow** if it exhibits any of the following anti-patterns:

1. **Teleological / Consequential Opening**: The note opens with _"X is an important tool that serves to..."_ instead of an irreducible structural definition of what X is.
2. **Missing Decomposition**: The note describes interactions without first naming and isolating the constituent parts, actors, or state machines.
3. **Absent Internal Machinery**: The note explains what happens on the surface without describing data structures, algorithms, invariants, or mathematical models.
4. **Evaluative Fluff**: The prose relies on subjective adjectives (_moderno, eficiente, robusto, crucial_) to mask the absence of technical specifics.
5. **No Architectural Diagrams**: Complex multi-step mechanisms or state transitions are described purely in vague text without a structural Mermaid diagram.
6. **Deficient Backmatter**: The note has fewer than 5 annotated wikilinks or glossary definitions lacking vivid cognitive pegs.

---

## Stage 2: Autonomous Technical Research

Before interrupting the user with questions, the agent must autonomously research the domain:

- Explore related vault notes to identify existing definitions, interfaces, and taxonomy.
- Investigate primary specifications, RFCs, statutory frameworks, or canonical literature.
- Formulate concrete proposed answers for missing mechanisms, formulas, and state models.

---

## Stage 3: The Hybrid Socratic / Grill-Me Protocol

The agent must follow a **hybrid interaction model**:

1. **Autonomous Proposal First**: Present the identified technical gaps along with concrete drafted solutions derived from research.
2. **Targeted Inquiries Only**: Use the `ask_question` tool **strictly one question at a time**, reserved for:
   - Genuine doctrinal or theoretical divergences (e.g., competing schools of thought).
   - Ambiguous boundary decisions (e.g., whether a specialized variant warrants its own atomic note).
   - Concrete application preferences (e.g., choosing x86-64 vs. AArch64 for assembly illustrations).

---

## Stage 4: Deep Note Canonical Structure

When enriching the note, restructure it according to the canonical anatomy:

### 1. Frontmatter

- Synchronized timestamp, tags, aliases, and an abstract between 100 and 300 characters following _definition-before-context_.

### 2. Section 1: Direct Structural Definition

- Exactly one clear sentence defining the object, followed by its primary classification.

### 3. Section 2: Formal Decomposition

- Exhaustive enumeration of structural parts, stages, or actors before explaining their dynamics.

### 4. Section 3: Internal Mechanism & Execution Flow

- Step-by-step operational machinery, accompanied by an explicit Mermaid flowchart or state diagram with double-quoted labels.

### 5. Section 4: Quantitative Characteristics, Complexity & Edge Cases

- Big-O time/space bounds, concurrency hazards, boundary conditions, failure recovery, or statutory exceptions.

### 6. Section 5: Standard Backmatter

- `%% link-block` with at least 5 substantive, single-sentence annotated connections.
- `%% glossary-block` with at least 5 entries featuring an objective definition followed by an intuitive cognitive peg.
