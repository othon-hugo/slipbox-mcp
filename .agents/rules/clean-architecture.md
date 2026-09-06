# Clean Architecture Rules for Slipbox MCP

This document defines the architectural boundaries, dependency directions, and structural invariants of the Slipbox MCP Beta codebase.

## 1. The Four Concentric Layers

The codebase is organized into four concentric layers following Clean Architecture and Domain-Driven Design (DDD):

```text
[Interfaces] (MCP Server, CLI)
    │
    ▼
[Application] (Commands, Queries, Normalization, DTOs)
    │
    ▼
[Domain] (Entities, Value Objects, Enums, Domain Events, Policies, Repositories)
    ▲
    │ (Implements abstract repository interfaces)
[Infrastructure] (AST Parser, Atomic Filesystem, SQLite Read Model)
```

### Layer 1: Domain (`src/slipbox/domain/`)

- **Purity**: Zero external dependencies on I/O frameworks, disk, networks, or databases.
- **Components**:
  - `enums.py`: Strictly typed enumerations (`VaultFolder`, `FolderScope`, `SupportedLanguage`, `FrontmatterField`, `BackmatterBlock`, etc.).
  - `value_objects.py`: Immutable value objects (`NoteId`, `Slug`, `NoteAbstract`, `TimestampDate`, `Wikilink`, `Tag`).
  - `models.py`: Aggregate roots and entities (`Note`, `NoteMetadata`, `NoteBody`, `CanvasMap`).
  - `events.py`: Domain events (`NoteCreatedEvent`, `NotePromotedEvent`, `NoteDemotedEvent`, `NoteArchivedEvent`, `NoteSlugRenamedEvent`).
  - `policies.py`: Specification and Rule Object Pattern (`PermanentNotePolicy`, `FleetingNotePolicy`, `NoteRule`, `PolicyContext`).
  - `repositories.py`: Abstract Protocol interfaces (`NoteRepository`, `CanvasRepository`).
- **Invariants**:
  - Never import from `application`, `infrastructure`, or `interfaces`.
  - No disk I/O (`open()`, `Path.exists()`, `os.remove()`). External existence queries must pass through `PolicyContext.file_exists_lookup`.

### Layer 2: Application (`src/slipbox/application/`)

- **Role**: Orchestrates domain objects and use cases. Knows what to do, not how to store.
- **Components**:
  - `dtos.py`: Input/output data transfer objects and `ToolResult[T]`.
  - `commands/`: Mutation use cases (`CreateNote`, `PromoteNote`, `DemoteNote`, `ArchiveNote`, `UnarchiveNote`, `RenameSlug`, `UpdateTitle`, `UpdateAbstract`, `UpdateBody`, `PatchBodyPattern`, `AddNoteLink`, `RemoveNoteLink`, etc.).
  - `queries/`: Read-only queries (`ReadNote`, `InspectNote`, `TraceConnections`, `AuditNote`, `SearchNotes`).
  - `services/`: Domain-adjacent application services (`NormalizationService`).
- **Invariants**:
  - Interacts with infrastructure exclusively via abstract interfaces defined in the domain layer.
  - Never imports from `interfaces`.

### Layer 3: Infrastructure (`src/slipbox/infrastructure/`)

- **Role**: Concrete adapters for external systems, storage, and file formats.
- **Components**:
  - `parser/`: AST engine using `markdown-it-py`, custom tokenizers for `%%` blocks and `[[wikilinks]]`, and round-trip serializer.
  - `filesystem/`: Safe path resolution, two-phase atomic file writes (`atomic_write`), and `FilesystemNoteRepository`.
  - `database/`: SQLite connection manager (WAL mode), normalized relational schema, projection handlers for domain events, and query service.
- **Invariants**:
  - Markdown files on disk are the **sole source of truth**.
  - SQLite is strictly an ephemeral **Read Model**, fully reconstructible via full vault scan.
  - All paths stored in SQLite and wikilinks are strictly normalized relative paths to the vault root. Absolute paths are forbidden and rejected.

### Layer 4: Interfaces (`src/slipbox/interfaces/`)

- **Role**: Entrypoints and delivery mechanisms for agents and humans.
- **Components**:
  - `mcp/`: FastMCP server exposing domain-oriented tools and `slipbox://` resources.
  - `cli/`: Command-line interface with `--sync-db`, `--transport`, `--slipbox-path`.
- **Invariants**:
  - Tools are thin facades: they parse input into DTOs, invoke use cases, and wrap the response in `ToolResult[T]`.

---

## 2. Invariant: Strict Relative Paths

- All file references, note links, database records, and tool outputs must use paths relative to the vault root (e.g., `notes/20260530121554.estado.md`).
- Absolute paths are strictly forbidden in internal representations.
- Path normalization must prevent directory traversal (`..`) and escape outside the vault.

---

## 3. Invariant: Two-Phase Atomic Writes & Compensating Rollbacks

- File modifications must write to a temporary file (`.tmp.PID.UUID`) in the target directory first, sync to disk, and atomically replace (`os.replace`) the destination.
- In multi-file operations (e.g., `rename_note_slug` updating backlinks across 20 files), all changes must record a reverse action. If any write fails, all previous writes must roll back immediately.

---

## 4. Invariant: Zero Emojis and Readable Code

- No emojis are allowed in code, docstrings, logs, exceptions, commit messages, or tool outputs.
- Adhere strictly to the Stepdown Rule: imports -> invariants/constants -> public methods -> private helpers.
- Universal Named Arguments for all calls with 2+ arguments.
