# Domain Modeling Rules for Slipbox MCP

This document governs the modeling standards, value objects, invariants, and aggregate roots within the pure Domain layer of Slipbox MCP.

## 1. Zero Primitive Obsession

Raw primitive types (`str`, `int`, `list`) must never represent domain concepts with business invariants. Use immutable `@dataclass(frozen=True)` value objects:

- **`NoteId`**: Wraps a strict 14-digit numeric string (`AAAAMMDDHHMMSS`). Must be monotonic. Immutable once created.
- **`Slug`**: Wraps a normalized kebab-case string (`[a-z0-9-]+`). Derived from title or user input via `unidecode`.
- **`NoteAbstract`**: Wraps a concise summary. Validates length between 100 and 300 characters.
- **`TimestampDate`**: Wraps a validated date matching `YYYY-MM-DD HH:MM:SS`. Its numeric digits must match `NoteId` exactly.
- **`Wikilink`**: Represents `[[target]]` or `[[target|alias]]`. Distinguishes between file anchors (`YYYYMMDDHHMMSS.slug`) and conceptual placeholders (`Conceito`).
- **`Tag`**: Wraps a normalized lowercase kebab-case tag, supporting nested paths (`cat/subcat`).

---

## 2. Invariant: Sub-second Monotonic IDs

- Standard timestamps have 1-second resolution (`YYYYMMDDHHMMSS`). In batch creation or automated agent execution, multiple notes can be generated within the same physical second.
- The `MonotonicIdGenerator` guarantees strict monotonicity:
  - If `current_timestamp <= last_timestamp`, the logical counter increments the second field deterministically, advancing into the immediate next logical second.
  - Generates strictly 14 numeric digits.
  - Never duplicates an ID, even when called concurrently or in tight loops.

---

## 3. Invariant: Disambiguation on Collisions

- Notes are uniquely identified by their immutable 14-digit `NoteId` or relative vault path (`notes/20260530121554.slug.md`).
- Slugs and titles may collide across different folders or different times.
- Any tool taking a loose `identifier` (e.g., `archive_note(identifier="estado")`) must:
  1. Match by exact 14-digit `NoteId`.
  2. If not a 14-digit ID, match by exact relative path.
  3. If not a path, search by slug. If more than 1 file matches the slug, **reject the operation with an ambiguous collision error** listing the candidates and requesting the explicit `NoteId`.

---

## 4. Policy Pattern (Specification + Rule Object + Notification)

- Policies govern note maturity (`PermanentNotePolicy` for `notes/`, `FleetingNotePolicy` for `inbox/`).
- Each invariant is an independent `NoteRule`:
  - Receives `Note` and `PolicyContext(file_exists_lookup=...)`.
  - Evaluates without performing direct I/O.
  - Returns `list[PolicyViolation]` with severity (`ERROR` or `WARNING`) and an actionable `suggested_action`.
- A note can be promoted to permanent status only if `len(violations_with_error) == 0`.
