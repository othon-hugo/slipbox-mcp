---
name: slipbox-note-proposal
description: Workflow for understanding user domain goals, auditing vault coverage, proposing structured concept graphs, and presenting actionable roadmaps.
---

# Workflow: Proposing Notes & Concept Graphs

## Overview

This workflow guides agents in scoping new study tracks or technical domains, identifying missing knowledge assets in the vault, generating an interactive dual concept graph, and offering a decision roadmap to the user.

---

## Stage 1: Domain Elicitation & Intent Analysis

1. **Elicit the Core Domain**: Identify whether the user's objective is broad mastery (e.g., "Compiler Engineering", "Constitutional Law"), targeted mechanism understanding (e.g., "Raft Consensus"), or system design synthesis.
2. **Identify Theoretical Boundaries**: Distinguish between fundamental models, intermediate representations, concrete algorithms, and runtime systems.

---

## Stage 2: Vault Pre-Reconnaissance & Inventory Census

Before presenting any proposal, run a systematic audit of the current vault state:

1. **Existing Permanent Notes (`notes/`)**: Inventory all mastered concepts in the domain.
2. **Fleeting Notes in Inbox (`inbox/`)**: Identify existing drafts that should be qualified and promoted rather than recreated.
3. **Knowledge Gaps**: Identify missing prerequisite models, specialized mechanisms, and downstream applications.

---

## Stage 3: The Mandatory Dual Graph Visualization Format

The proposal presented to the user MUST contain two complementary structural views:

### 3.1 View A: Conceptual Topology Diagram (Mermaid)

Provide a bird's-eye architectural view showing dependency flows, component hierarchies, and execution phases. All node labels and edge labels must strictly use double quotes.

```mermaid
flowchart TD
    subgraph Dominio_Exemplo ["Exemplo de Topologia Conceitual"]
        Hub["MOC / Conceito Raiz"] --> ModA["Módulo 1: Modelo Teórico"]
        Hub --> ModB["Módulo 2: Mecanismo de Execução"]
        ModA --> Note1["Nota Atômica A1"]
        ModA --> Note2["Nota Atômica A2"]
        ModB --> Note3["Nota Atômica B1"]
        Note1 -.->|"dependência formal"| Note3
    end
```

### 3.2 View B: Comprehensive Markdown Domain Table

Provide a granular matrix detailing every proposed note, its current status, atomic scope, and recommended action.

| Conceito / Título    | Categoria / Eixo          | Status no Cofre                                           | Escopo Atômico Proposto                                          | Ação Recomendada                   |
| :------------------- | :------------------------ | :-------------------------------------------------------- | :--------------------------------------------------------------- | :--------------------------------- |
| **Nome do Conceito** | Teórico / Mecanismo / MOC | `Permanente (notes/)` / `Rascunho (inbox/)` / `Nova Nota` | Resumo de 1 frase definindo a fronteira conceitual única da nota | Promover / Enriquecer / Criar Nova |

---

## Stage 4: Actionable Roadmap & Decision Tree

Conclude the proposal by giving the user clear, structured pathways forward:

- **Path 1 (Top-Down / Architectural)**: Author or update the Topic Map of Content (MOC / Canvas) first, establishing the global framework before drilling into leaf notes.
- **Path 2 (Bottom-Up / Foundational)**: Author foundational prerequisite notes first, building the ground truth before synthesizing higher-level abstractions.
- **Path 3 (Inbox Qualification)**: Focus first on auditing and promoting pending inbox drafts before generating new files.

Seek immediate alignment from the user on which path to initiate.
