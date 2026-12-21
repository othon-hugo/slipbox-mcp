---
trigger: always_on
---

# Rule: Slipbox Terminology Precision & Analytical Neutrality

## Purpose & Scope

This rule governs conceptual precision, expository sequencing, and vocabulary discipline across all Slipbox notes. It ensures that notes are written as permanent, objective reference assets rather than transient conversational explanations.

---

## 1. Definition Before Context (Sequencing Standard)

When explaining any institute, mechanism, theory, or technology, the agent must adhere to this invariant expository sequence:

1. **Direct Self-Contained Definition**: Answer _"What is this?"_ without referencing external utility, comparisons, or consequences.
2. **Mandatory Decomposition**: Name all structural parts, stages, or actors before explaining interactions.
3. **Internal Mechanism**: Explain how the parts operate and interact.
4. **Context & Relations**: Only now explain why it exists (purpose), what problems it solves, its historical origins, and comparisons with other concepts.

> **Strict Rule**: Never open an explanation with importance, history, comparison, or consequences. The reader must understand the object before understanding its external relations.

### Good vs. Bad Definition Sequencing

- **Bad (Teleological & Consequential Opening)**:
  > _"O controle de constitucionalidade é um instrumento fundamental para a manutenção do Estado de Direito, pois impede que leis abusivas violem os direitos e garantias fundamentais do cidadão."_
- **Good (Direct Structural Definition)**:
  > _"Controle de constitucionalidade é o mecanismo jurisdicional de verificação da conformidade vertical de atos normativos infraconstitucionais em relação às normas formais e materiais da Constituição."_

---

## 2. Analytical Neutrality (Ban on Evaluative Fluff)

Subjective, emotional, or evaluative adjectives are strictly banned from technical and conceptual prose:

- **Banned Words**: _importante, poderoso, robusto, eficiente, moderno, avançado, crucial, indispensável, transformador._

### The Verifiable Characteristic Standard

Every claim must be grounded in measurable, countable, or statutory characteristics:

- _If a statement cannot be measured, mathematically evaluated, or cited directly from a primary norm/specification, it is a subjective judgment and must be rewritten as objective fact._

### Good vs. Bad Neutrality Examples

- **Bad (Subjective Praise)**:
  > _"O protocolo Raft é um algoritmo de consenso moderno e extremamente poderoso que resolve os problemas do complexo Paxos."_
- **Good (Verifiable Technical Characteristics)**:
  > _"O protocolo Raft é um algoritmo de consenso distribuído para máquinas de estados replicadas que decompõe a coordenação de consenso em três subproblemas independentes: eleição de líder, replicação de log e garantia de segurança."_

---

## 3. Clear Semantic Boundaries

Maintain strict semantic separation between adjacent conceptual categories:

| Semantic Boundary        | Distinction                                                                 | Good Identification                                                                            | Confusion to Avoid                                                                                             |
| :----------------------- | :-------------------------------------------------------------------------- | :--------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------- |
| **Entity vs. Attribute** | The actor/object itself vs. the legal or technical capacity it holds.       | `Pessoa Jurídica` (the entity) vs. `Personalidade Jurídica` (the legal attribute).             | Calling a government department a "person" when it is an internal organ without personality.                   |
| **Concept vs. Instance** | The theoretical abstraction vs. the concrete software/tool implementing it. | `Modelo Relacional` (abstract data model) vs. `PostgreSQL` (specific database engine).         | Stating that relational databases require SQL (SQL is an implementation language, not the mathematical model). |
| **Mechanism vs. Policy** | The concrete operational machinery vs. the overarching goal or rule.        | `Two-Phase Locking (2PL)` (the lock mechanism) vs. `Serializabilidade` (the concurrency goal). | Treating the goal as the mechanism itself.                                                                     |

---

## 4. Plain-Text Terminology in Prose & Backmatter-Only Links

Conceptual terms referenced in the body prose must be written strictly as **plain text** (never as inline wikilinks `[[...]]` or inline Markdown links `[text](destination)`), except when illustrating syntax inside fenced code blocks or inline code spans. All graph connections and term definitions belong exclusively in `%% link-block` and `%% glossary-block`.

---

## 5. Glossary Block Specification (`glossary-block`)

Every entry in `%% glossary-block` must deliver two distinct elements:

1. **Crisp Objective Definition**: Exactly one self-contained sentence defining the term.
2. **Cognitive Peg / Mnemonic Metaphor**: A memorable mental model, intuitive analogy, or physical comparison that anchors long-term recall.

### Good vs. Bad Glossary Examples

- **Bad (Circular or Dry Definition without Mnemonic)**:

  ```markdown
  %% glossary-block

  - [[Imunidade Tributária]]: Prerrogativa constitucional que impede a cobrança de impostos.
    %%
  ```

- **Good (Objective Definition + Vivid Cognitive Peg)**:

  ```markdown
  %% glossary-block

  - [[Imunidade Tributária]]: Limitação constitucional ao poder de tributar que veda expressamente a instituição de impostos sobre determinados bens, pessoas ou serviços — funcione mentalmente como um "escudo protetor intransponível" cravado na Constituição que desativa a incidência da norma tributária na origem.
    %%
  ```
