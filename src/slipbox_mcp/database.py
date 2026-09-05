"""
Relational SQLite persistence and indexing layer for the Slipbox vault.
Manages metadata, tags, aliases, wikilinks, and canvas structures.
Enforces strict vault-relative paths, WAL mode, foreign keys, and transactional safety.
"""

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

from slipbox_mcp.blocks import parse_block_items
from slipbox_mcp.models import NoteDocument

# [Constants & Invariants]

CURRENT_SCHEMA_VERSION: Final[int] = 1
BUSY_TIMEOUT_MS: Final[int] = 5000
BODY_PREVIEW_LIMIT: Final[int] = 300


# [Domain Class]


class VaultDatabase:
    """Manages the SQLite database index for notes, links, tags, and canvases."""

    def __init__(self, db_path: Path, vault_root: Path) -> None:
        if db_path is None:
            raise TypeError("VaultDatabase: 'db_path' cannot be None.")
        if vault_root is None:
            raise TypeError("VaultDatabase: 'vault_root' cannot be None.")

        self._db_path: Path = Path(db_path).resolve()
        self._vault_root: Path = Path(vault_root).resolve()

        # Ensure parent directory (e.g. <vault_root>/vault) exists
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_schema()

    # [Properties]

    @property
    def db_path(self) -> Path:
        """The absolute path to the SQLite database file."""
        return self._db_path

    @property
    def vault_root(self) -> Path:
        """The absolute path to the vault root directory."""
        return self._vault_root

    # [Connection Management]

    @contextmanager
    def transaction(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager for resilient transactional database execution.

        Automatically commits on successful exit or rolls back on exception.
        Always configures WAL journal mode, normal sync, foreign keys, and busy timeout.
        """
        conn = sqlite3.connect(database=str(self._db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
            conn.execute("PRAGMA synchronous = NORMAL;")
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS};")
            with conn:
                yield conn
        finally:
            conn.close()

    # [Public Mutation API]

    def upsert_note(self, doc: NoteDocument, mtime_ns: int) -> None:
        """Inserts or updates a note and all its relations in the database.

        All file paths are validated and converted to vault-relative paths.
        """
        relative_path = self._ensure_relative_path(path=doc.relative_path)
        now_iso = datetime.now(UTC).isoformat()
        body_preview = doc.body[:BODY_PREVIEW_LIMIT].strip() if doc.body else ""

        with self.transaction() as conn:
            # 1. Upsert base note record
            conn.execute(
                """
                INSERT INTO notes (
                    id, slug, title, subtitle, folder, filename,
                    relative_path, file_mtime_ns, language, date,
                    char_count, is_valid_zettelkasten, body_preview, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    slug = excluded.slug,
                    title = excluded.title,
                    subtitle = excluded.subtitle,
                    folder = excluded.folder,
                    filename = excluded.filename,
                    relative_path = excluded.relative_path,
                    file_mtime_ns = excluded.file_mtime_ns,
                    language = excluded.language,
                    date = excluded.date,
                    char_count = excluded.char_count,
                    is_valid_zettelkasten = excluded.is_valid_zettelkasten,
                    body_preview = excluded.body_preview,
                    updated_at = excluded.updated_at;
                """,
                (
                    doc.id,
                    doc.slug,
                    doc.frontmatter.title,
                    doc.h1_subtitle,
                    doc.folder,
                    Path(doc.absolute_path).name,
                    relative_path,
                    mtime_ns,
                    doc.frontmatter.language,
                    doc.frontmatter.date,
                    doc.char_count,
                    1 if doc.is_valid_zettelkasten else 0,
                    body_preview,
                    now_iso,
                ),
            )

            # 2. Synchronize tags
            conn.execute("DELETE FROM note_tags WHERE note_id = ?;", (doc.id,))
            for tag in doc.frontmatter.tags:
                cleaned_tag = tag.strip().lower()
                if cleaned_tag:
                    conn.execute(
                        "INSERT OR IGNORE INTO note_tags (note_id, tag) VALUES (?, ?);",
                        (doc.id, cleaned_tag),
                    )

            # 3. Synchronize aliases
            conn.execute("DELETE FROM note_aliases WHERE note_id = ?;", (doc.id,))
            for alias in doc.frontmatter.alias:
                cleaned_alias = alias.strip()
                if cleaned_alias:
                    conn.execute(
                        "INSERT OR IGNORE INTO note_aliases (note_id, alias) VALUES (?, ?);",
                        (doc.id, cleaned_alias),
                    )

            # 4. Synchronize outgoing links and relations
            conn.execute("DELETE FROM note_links WHERE source_id = ?;", (doc.id,))

            # 4a. Delimited link-block items
            if doc.link_block_raw:
                for target, desc in parse_block_items(doc.link_block_raw):
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO note_links (
                            source_id, target_ref, target_id, description, block_type
                        ) VALUES (?, ?, ?, ?, 'link-block');
                        """,
                        (doc.id, target, self._resolve_target_id(target), desc),
                    )

            # 4b. Delimited glossary-block items
            if doc.glossary_block_raw:
                for target, desc in parse_block_items(doc.glossary_block_raw):
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO note_links (
                            source_id, target_ref, target_id, description, block_type
                        ) VALUES (?, ?, ?, ?, 'glossary-block');
                        """,
                        (doc.id, target, self._resolve_target_id(target), desc),
                    )

            # 4c. Inline body wikilinks
            for wikilink in doc.wikilinks:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO note_links (
                        source_id, target_ref, target_id, description, block_type
                    ) VALUES (?, ?, ?, NULL, 'body');
                    """,
                    (doc.id, wikilink, self._resolve_target_id(wikilink)),
                )

    def delete_note(self, note_id: str) -> None:
        """Deletes a note record and cascades deletion to tags, aliases, and links."""
        with self.transaction() as conn:
            conn.execute("DELETE FROM notes WHERE id = ?;", (note_id,))

    def delete_notes_not_in(self, valid_ids: set[str]) -> None:
        """Evicts stored notes whose files no longer exist on disk."""
        with self.transaction() as conn:
            if not valid_ids:
                conn.execute("DELETE FROM notes;")
                return

            placeholders = ",".join("?" for _ in valid_ids)
            conn.execute(
                f"DELETE FROM notes WHERE id NOT IN ({placeholders});",
                list(valid_ids),
            )

    def upsert_canvas(
        self,
        canvas_id: str,
        slug: str,
        title: str,
        relative_path: str,
        mtime_ns: int,
        nodes: list[Any],
        edges: list[Any],
    ) -> None:
        """Inserts or updates an Obsidian Canvas record in the database."""
        normalized_relative_path = self._ensure_relative_path(path=relative_path)
        now_iso = datetime.now(UTC).isoformat()
        filename = Path(normalized_relative_path).name

        with self.transaction() as conn:
            conn.execute(
                """
                INSERT INTO canvases (
                    id, slug, title, filename, relative_path,
                    file_mtime_ns, node_count, edge_count, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    slug = excluded.slug,
                    title = excluded.title,
                    filename = excluded.filename,
                    relative_path = excluded.relative_path,
                    file_mtime_ns = excluded.file_mtime_ns,
                    node_count = excluded.node_count,
                    edge_count = excluded.edge_count,
                    updated_at = excluded.updated_at;
                """,
                (
                    canvas_id,
                    slug,
                    title,
                    filename,
                    normalized_relative_path,
                    mtime_ns,
                    len(nodes),
                    len(edges),
                    now_iso,
                ),
            )

            # Synchronize canvas nodes
            conn.execute("DELETE FROM canvas_nodes WHERE canvas_id = ?;", (canvas_id,))
            for node in nodes:
                node_id = node.id if hasattr(node, "id") else str(node.get("id", ""))
                node_type = node.type if hasattr(node, "type") else str(node.get("type", "unknown"))
                raw_file_ref = node.file if hasattr(node, "file") else node.get("file")
                normalized_file_ref = self._ensure_relative_path(path=raw_file_ref) if raw_file_ref else None

                conn.execute(
                    """
                    INSERT INTO canvas_nodes (canvas_id, node_id, node_type, file_ref)
                    VALUES (?, ?, ?, ?);
                    """,
                    (canvas_id, node_id, node_type, normalized_file_ref),
                )

    def delete_canvas(self, canvas_id: str) -> None:
        """Deletes a canvas record and its nodes."""
        with self.transaction() as conn:
            conn.execute("DELETE FROM canvases WHERE id = ?;", (canvas_id,))

    def delete_canvases_not_in(self, valid_ids: set[str]) -> None:
        """Evicts stored canvases whose files no longer exist on disk."""
        with self.transaction() as conn:
            if not valid_ids:
                conn.execute("DELETE FROM canvases;")
                return

            placeholders = ",".join("?" for _ in valid_ids)
            conn.execute(
                f"DELETE FROM canvases WHERE id NOT IN ({placeholders});",
                list(valid_ids),
            )

    # [Public Query API]

    def get_note_mtime(self, note_id: str) -> int | None:
        """Retrieves the cached modification time for a note in nanoseconds."""
        with self.transaction() as conn:
            row = conn.execute("SELECT file_mtime_ns FROM notes WHERE id = ?;", (note_id,)).fetchone()
            return row["file_mtime_ns"] if row else None

    def get_all_stored_note_ids(self) -> set[str]:
        """Returns the set of all note IDs stored in the database."""
        with self.transaction() as conn:
            cursor = conn.execute("SELECT id FROM notes;")
            return {row["id"] for row in cursor.fetchall()}

    def get_all_stored_canvas_ids(self) -> set[str]:
        """Returns the set of all canvas IDs stored in the database."""
        with self.transaction() as conn:
            cursor = conn.execute("SELECT id FROM canvases;")
            return {row["id"] for row in cursor.fetchall()}

    def get_backlinks_for_note(
        self,
        note_id: str,
        note_slug: str,
        title: str,
        aliases: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieves all incoming links pointing to this note from across the vault."""
        all_targets = [note_id, note_slug, f"{note_id}.{note_slug}", title]
        if aliases:
            all_targets.extend(aliases)

        placeholders = ",".join("?" for _ in all_targets)
        with self.transaction() as conn:
            cursor = conn.execute(
                f"""
                SELECT 
                    nl.source_id,
                    n.title AS source_title,
                    n.relative_path AS source_relative_path,
                    n.folder AS source_folder,
                    nl.target_ref,
                    nl.description,
                    nl.block_type
                FROM note_links nl
                JOIN notes n ON nl.source_id = n.id
                WHERE nl.target_id = ? OR nl.target_ref IN ({placeholders})
                ORDER BY n.relative_path ASC;
                """,
                [note_id, *all_targets],
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_outgoing_links_for_note(self, source_id: str) -> list[dict[str, Any]]:
        """Retrieves all outgoing references and concepts linked by this note."""
        with self.transaction() as conn:
            cursor = conn.execute(
                """
                SELECT
                    nl.target_ref,
                    nl.target_id,
                    target_note.title AS target_title,
                    target_note.relative_path AS target_relative_path,
                    target_note.folder AS target_folder,
                    nl.description,
                    nl.block_type
                FROM note_links nl
                LEFT JOIN notes target_note ON (
                    nl.target_id = target_note.id
                    OR nl.target_ref = target_note.slug
                    OR nl.target_ref = target_note.id
                )
                WHERE nl.source_id = ?
                ORDER BY nl.block_type ASC, nl.target_ref ASC;
                """,
                (source_id,),
            )
            rows = cursor.fetchall()
            results: list[dict[str, Any]] = []
            for row in rows:
                row_dict = dict(row)
                row_dict["is_resolved"] = row_dict["target_title"] is not None
                results.append(row_dict)
            return results

    def get_vault_stats(self) -> dict[str, Any]:
        """Aggregates comprehensive structural statistics directly from the database."""
        with self.transaction() as conn:
            total_notes = conn.execute("SELECT COUNT(*) AS c FROM notes;").fetchone()["c"]
            inbox_count = conn.execute("SELECT COUNT(*) AS c FROM notes WHERE folder = 'inbox';").fetchone()["c"]
            notes_count = conn.execute("SELECT COUNT(*) AS c FROM notes WHERE folder = 'notes';").fetchone()["c"]
            archive_count = conn.execute("SELECT COUNT(*) AS c FROM notes WHERE folder = 'archive';").fetchone()["c"]
            total_canvases = conn.execute("SELECT COUNT(*) AS c FROM canvases;").fetchone()["c"]
            total_tags = conn.execute("SELECT COUNT(DISTINCT tag) AS c FROM note_tags;").fetchone()["c"]

            avg_char_row = conn.execute("SELECT AVG(char_count) AS avg_chars FROM notes;").fetchone()
            avg_char_count = round(avg_char_row["avg_chars"], 2) if avg_char_row and avg_char_row["avg_chars"] else 0.0

            # Language breakdown
            lang_cursor = conn.execute("SELECT language, COUNT(*) AS count FROM notes GROUP BY language ORDER BY count DESC;")
            languages = {row["language"]: row["count"] for row in lang_cursor.fetchall()}

            # Orphan notes: notes that have no incoming links and no outgoing links
            orphan_cursor = conn.execute(
                """
                SELECT COUNT(*) AS c FROM notes n
                WHERE n.id NOT IN (
                    SELECT DISTINCT source_id FROM note_links
                )
                AND n.id NOT IN (
                    SELECT DISTINCT target_id FROM note_links WHERE target_id IS NOT NULL
                )
                AND n.slug NOT IN (
                    SELECT DISTINCT target_ref FROM note_links
                );
                """
            )
            orphan_count = orphan_cursor.fetchone()["c"]

            return {
                "total_notes": total_notes,
                "inbox_notes": inbox_count,
                "permanent_notes": notes_count,
                "archive_notes": archive_count,
                "total_canvases": total_canvases,
                "unique_tags_count": total_tags,
                "orphan_notes_count": orphan_count,
                "average_character_count": avg_char_count,
                "languages": languages,
            }

    # [Private Initialization & Path Helpers]

    def _ensure_relative_path(self, path: Path | str) -> str:
        """Validates that a path is relative to vault root and formats it as a relative string."""
        p = Path(path)
        if p.is_absolute():
            try:
                resolved = p.resolve()
                return str(resolved.relative_to(self._vault_root))
            except ValueError:
                raise ValueError(f"Path '{path}' is outside the vault root '{self._vault_root}'.")

        # Ensure normalized relative representation
        return str(Path(p))

    def _resolve_target_id(self, target_ref: str) -> str | None:
        """Extracts a 14-digit timestamp ID from target reference if present."""
        clean = target_ref.strip()
        if clean.startswith("[[") and clean.endswith("]]"):
            clean = clean[2:-2].strip()

        # Format: 20260530121554 or 20260530121554.slug
        candidate = clean.split(".")[0]
        if len(candidate) == 14 and candidate.isdigit():
            return candidate
        return None

    def _initialize_schema(self) -> None:
        """Creates tables, foreign keys, and indexes if not already present."""
        with self.transaction() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                );
                """
            )

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS notes (
                    id TEXT PRIMARY KEY,
                    slug TEXT NOT NULL,
                    title TEXT NOT NULL,
                    subtitle TEXT,
                    folder TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    relative_path TEXT NOT NULL UNIQUE,
                    file_mtime_ns INTEGER NOT NULL,
                    language TEXT NOT NULL,
                    date TEXT NOT NULL,
                    char_count INTEGER NOT NULL,
                    is_valid_zettelkasten INTEGER NOT NULL,
                    body_preview TEXT,
                    updated_at TEXT NOT NULL
                );
                """
            )

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS note_tags (
                    note_id TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
                    tag TEXT NOT NULL,
                    PRIMARY KEY (note_id, tag)
                );
                """
            )

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS note_aliases (
                    note_id TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
                    alias TEXT NOT NULL,
                    PRIMARY KEY (note_id, alias)
                );
                """
            )

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS note_links (
                    source_id TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
                    target_ref TEXT NOT NULL,
                    target_id TEXT,
                    description TEXT,
                    block_type TEXT NOT NULL,
                    PRIMARY KEY (source_id, target_ref, block_type)
                );
                """
            )

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS canvases (
                    id TEXT PRIMARY KEY,
                    slug TEXT NOT NULL,
                    title TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    relative_path TEXT NOT NULL UNIQUE,
                    file_mtime_ns INTEGER NOT NULL,
                    node_count INTEGER NOT NULL,
                    edge_count INTEGER NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS canvas_nodes (
                    canvas_id TEXT NOT NULL REFERENCES canvases(id) ON DELETE CASCADE,
                    node_id TEXT NOT NULL,
                    node_type TEXT NOT NULL,
                    file_ref TEXT,
                    PRIMARY KEY (canvas_id, node_id)
                );
                """
            )

            # Indexes for high performance querying
            conn.execute("CREATE INDEX IF NOT EXISTS idx_notes_folder ON notes(folder);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_notes_slug ON notes(slug);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_notes_language ON notes(language);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_note_tags_tag ON note_tags(tag);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_note_links_target_ref ON note_links(target_ref);")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_note_links_target_id ON note_links(target_id);")

            # Record initial migration
            conn.execute(
                """
                INSERT OR IGNORE INTO schema_migrations (version, applied_at)
                VALUES (?, ?);
                """,
                (CURRENT_SCHEMA_VERSION, datetime.now(UTC).isoformat()),
            )

        try:
            self._db_path.chmod(0o666)
        except OSError:
            pass


__all__: Final[list[str]] = [
    "BUSY_TIMEOUT_MS",
    "CURRENT_SCHEMA_VERSION",
    "VaultDatabase",
]
