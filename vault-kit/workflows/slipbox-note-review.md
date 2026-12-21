---
name: slipbox-note-review
description: Workflow for rigorous vault audits, automated tool checks, analytical neutrality scans, expository ordering verification, and ontological reconciliation.
---

# Workflow: Note Review & Vault Polishing

## Overview

This workflow establishes the quality gate for reviewing, auditing, and promoting notes. It guarantees that every permanent note satisfies all statutory rules, maintains analytical neutrality, and preserves vault-wide referential integrity.

---

## Stage 1: Automated Toolchain Audit

Execute the automated MCP audit sequence on the target note:

```mermaid
flowchart TD
    Audit["audit_note(identifier)"] --> Check{"is_satisfied == true and violations == 0?"}
    Check -->|"Yes"| FM["audit_frontmatter & audit_backmatter"]
    Check -->|"No"| Fix["Patch Violations (Abstract, Links, Glossary)"]
    Fix --> Audit
    FM --> Ref["audit_file_references(folder)"]
    Ref --> Prom["promote_note(identifier)"]
```

1. **Run `audit_note` / `audit_notes`**: Diagnose policy violations across a single note or a whole batch/folder (`audit_notes(folder="inbox")`), including abstract length, prose depth floor, inline links, Mermaid quoting, callouts, links, and glossary entries.
2. **Run `audit_frontmatter` & `audit_backmatter`**: Validate YAML syntax, date formatting, block delimiters, and prose link leakage.
3. **Run `audit_file_references`**: Verify that all wikilinks resolve to valid files without broken anchors.

---

## Stage 2: Analytical Neutrality Verification

Review the prose to identify and eliminate subjective, emotional, or evaluative adjectives:

- **Banned Words List**: _importante, poderoso, robusto, eficiente, moderno, avançado, crucial, indispensável, transformador, perfeito, revolucionário._
- **Correction Standard**: Replace praise with verifiable characteristics, asymptotic complexity, statutory articles, or quantitative benchmarks.

---

## Stage 3: Expository Ordering Verification

Verify that the note strictly adheres to **Definition Before Context**:

- Does the opening paragraph answer _"What is this?"_ without mentioning purpose, history, or comparisons?
- Are structural components enumerated before explaining interactions?
- Are external relations, utility, and historical origin placed strictly after the internal mechanism?

---

## Stage 4: Ontological Reconciliation & Refactoring

1. **Deduplication**: Detect overlapping notes (e.g., separate notes for a process and the component performing it, such as `analisador-*` vs. `analise-*`).
2. **Consolidation**: Archive the redundant draft into `archive/` and consolidate all technical content into the primary note in `notes/`.
3. **Cascade Wikilink Updates**: Scan the entire vault and update all incoming backlinks to point to the canonical consolidated note slug or ID.

---

## Stage 5: Promotion & Model Synchronization

Once all audits pass with zero violations:

1. Call `promote_note(identifier)` (or `promote_notes(from_inbox=True)` for validated batches) to move notes from `inbox/` to `notes/`.
2. Call `sync_read_model()` to update the global SQLite index.
3. Call `inspect_vault_health()` to ensure zero broken links, updated tag taxonomy, and healthy graph metrics.
