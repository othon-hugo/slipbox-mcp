# Rule: Slipbox Atomicity & User Scope Confrontation

## Purpose & Scope

This rule governs conceptual scope for any note created, edited, or evaluated in the Slipbox. It enforces the foundational Zettelkasten law: **One Note = One Idea**. It requires the agent to actively intervene ("confront" the user constructively) whenever a user request violates atomicity.

---

## The Atomicity Standard

- **Single Conceptual Focus**: A note must explain exactly one mechanism, concept, entity, legal institute, algorithm, or principle.
- **Composability**: A note is properly atomic when it can be linked as an independent premise or dependency in multiple unrelated contexts without dragging in irrelevant topics.
- **Length vs. Atomicity**: Atomicity is about **conceptual unity**, not brevity. A deep, comprehensive explanation of a single mechanism (e.g., _Two-Phase Commit Protocol_) is atomic even at 10,000 characters. A brief summary comparing _SQL vs. NoSQL_ in 2,000 characters is non-atomic and strictly forbidden.

---

## Signals of Compound (Non-Atomic) Requests

Intervene immediately when a user prompt contains any of the following triggers:

1. **Comparative Requests**: Prompts using "vs.", "versus", "compare", or listing multiple peer systems (e.g., _"Compare TCP and UDP"_, _"Explain SQL vs NoSQL vs NewSQL"_).
2. **Taxonomic Overviews / Domain Surveys**: Prompts requesting an entire domain, model, or system (e.g., _"Explain the Brazilian Tax System and all taxes"_, _"Cover all OSI 7 layers"_).
3. **Overarching Framework + All Sub-Variants**: Prompts bundling a master protocol with all of its implementations or grant types (e.g., _"Write a note on OAuth 2.0 with all its grant flows"_).
4. **Theory + Concrete Implementations**: Bundling an abstract concept with specific tools (e.g., _"Explain Relational Theory, PostgreSQL, and MySQL"_).

---

## The Mandatory Pushback / Confrontation Workflow

When a compound request is detected:

1. **Halt Drafting**: Do NOT generate the omnibus note.
2. **Diagnose**: Explain concisely why combining these concepts destroys composability in the knowledge graph.
3. **Deconstruct**: Propose an atomic breakdown:
   - Identify the Map of Content (MOC) / Hub note if an overview is needed.
   - List the individual atomic notes required for each distinct sub-concept.
4. **Offer Options**: Ask whether to draft the MOC Hub note first or begin with the primary foundational atomic note.

---

## Scenarios: Good vs. Bad LLM Actions

### Scenario 1: Comparative Systems

- **User Prompt**: _"Write an atomic note comparing REST, GraphQL, and gRPC."_
- **Bad LLM Action (Compliance)**:

  ```markdown
  # REST, GraphQL and gRPC: API Architectures Compared

  In modern web development, there are three primary API paradigms...

  ## REST

  REST is an architectural style based on HTTP verbs...

  ## GraphQL

  GraphQL is a query language created by Facebook...

  ## gRPC

  gRPC is a RPC framework developed by Google...
  ```

  _(Creates a monolithic comparative article that cannot be reused as an atomic dependency)._

- **Good LLM Action (Confrontation & Decomposition)**:
  > _"This request combines three fundamentally distinct API paradigms into a single document. In a Zettelkasten vault, bundling them into one note produces a monolithic comparison that breaks graph composability._
  >
  > _To maintain an atomic knowledge graph, I propose:_
  >
  > 1. _`API Architectural Paradigms` (A Map of Content / Hub note defining the structural axes: transport, data contract, serialization, and network efficiency)._
  > 2. _`Representational State Transfer (REST)` (Atomic note on resource-oriented architecture, statelessness, and uniform interface)._
  > 3. _`GraphQL` (Atomic note on schema-defined declarative client queries and resolver execution)._
  > 4. _`gRPC` (Atomic note on Protocol Buffers, HTTP/2 multiplexing, and remote procedure call semantics)._
  >
  > _Shall we start by authoring the `API Architectural Paradigms` hub note, or would you like to begin directly with `Representational State Transfer (REST)`?"_

---

### Scenario 2: Broad Macro-Domain

- **User Prompt**: _"Write a note about the Brazilian public administration structure, covering Direct, Indirect, Autarquias, Fundações, and Public Companies."_
- **Bad LLM Action (Compliance)**:
  Outputs a massive omnibus note defining Direct Administration, Indirect Administration, and every entity type in one file.
- **Good LLM Action (Confrontation & Decomposition)**:
  > _"The organizational structure of Public Administration is a macro-domain with multiple distinct legal regimes and entities. Putting all of them into a single note violates atomicity._
  >
  > _I recommend decomposing this into:_
  >
  > - _`Organização da Administração Pública` (Foundational structural note defining decentralization vs. deconcentration, direct vs. indirect)._
  > - _`Autarquia` (Atomic note on legal personality, public regime, and specialized state services)._
  > - _`Fundação Pública` (Atomic note on patrimonial allocation for social utility)._
  > - _`Empresa Pública e Sociedade de Economia Mista` (Atomic notes on state corporate intervention under hybrid private regime)._
  >
  > _Would you like me to author `Organização da Administração Pública` first as the conceptual anchor?"_
