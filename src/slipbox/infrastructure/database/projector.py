"""Domain event projector updating SQLite Read Model tables."""

from __future__ import annotations

from slipbox.domain.events import (
    NoteArchivedEvent,
    NoteDemotedEvent,
    NotePromotedEvent,
    NoteSlugRenamedEvent,
    NoteUnarchivedEvent,
)
from slipbox.domain.models import CanvasMap, Note
from slipbox.domain.value_objects import NoteId
from slipbox.infrastructure.database.connection import DatabaseConnectionManager


class SQLiteEventProjector:
    """Projects domain entities and events into relational tables."""

    def __init__(self, connection_manager: DatabaseConnectionManager) -> None:
        self._conn_mgr = connection_manager

    def project_note(self, note: Note) -> None:
        """Upserts a full note and all associated relations into the read model."""
        with self._conn_mgr.get_connection() as conn:
            # 1. Upsert note
            conn.execute(
                """
                INSERT INTO notes (id, slug, title, abstract, folder, relative_path, date, language, prose, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                ON CONFLICT(id) DO UPDATE SET
                    slug=excluded.slug,
                    title=excluded.title,
                    abstract=excluded.abstract,
                    folder=excluded.folder,
                    relative_path=excluded.relative_path,
                    date=excluded.date,
                    language=excluded.language,
                    prose=excluded.prose,
                    updated_at=datetime('now');
                """,
                (
                    note.metadata.id.value,
                    note.slug.value,
                    note.metadata.title,
                    note.metadata.abstract.value if note.metadata.abstract else None,
                    note.folder.value,
                    note.relative_path,
                    note.metadata.date.value,
                    note.metadata.language.value,
                    note.body.prose,
                ),
            )

            # 2. Re-project tags
            conn.execute("DELETE FROM note_tags WHERE note_id = ?;", (note.metadata.id.value,))
            for tag in note.metadata.tags:
                conn.execute(
                    "INSERT INTO note_tags (note_id, tag) VALUES (?, ?);",
                    (note.metadata.id.value, tag.value),
                )

            # 3. Re-project aliases
            conn.execute("DELETE FROM note_aliases WHERE note_id = ?;", (note.metadata.id.value,))
            for alias in note.metadata.alias:
                conn.execute(
                    "INSERT INTO note_aliases (note_id, alias) VALUES (?, ?);",
                    (note.metadata.id.value, alias),
                )

            # 4. Re-project links
            conn.execute("DELETE FROM note_links WHERE source_id = ?;", (note.metadata.id.value,))
            for link in note.body.link_entries:
                target_id = link.target.extract_note_id()
                conn.execute(
                    """
                    INSERT INTO note_links (source_id, target, alias, description, is_file, target_id)
                    VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    (
                        note.metadata.id.value,
                        link.target.target,
                        link.target.alias,
                        link.description,
                        1 if link.target.is_file_reference else 0,
                        target_id.value if target_id else None,
                    ),
                )

            # 5. Re-project glossary
            conn.execute("DELETE FROM note_glossary WHERE note_id = ?;", (note.metadata.id.value,))
            for gloss in note.body.glossary_entries:
                target_id = gloss.term.extract_note_id()
                conn.execute(
                    """
                    INSERT INTO note_glossary (note_id, term, alias, definition, is_file, target_id)
                    VALUES (?, ?, ?, ?, ?, ?);
                    """,
                    (
                        note.metadata.id.value,
                        gloss.term.target,
                        gloss.term.alias,
                        gloss.definition,
                        1 if gloss.term.is_file_reference else 0,
                        target_id.value if target_id else None,
                    ),
                )

    def handle_note_promoted(self, event: NotePromotedEvent) -> None:
        """Projects promotion to permanent notes/."""
        with self._conn_mgr.get_connection() as conn:
            conn.execute(
                """
                UPDATE notes
                SET folder = ?, relative_path = ?, updated_at = datetime('now')
                WHERE id = ?;
                """,
                (event.to_folder.value, event.new_relative_path, event.note_id.value),
            )

    def handle_note_demoted(self, event: NoteDemotedEvent) -> None:
        """Projects demotion back to inbox/."""
        with self._conn_mgr.get_connection() as conn:
            conn.execute(
                """
                UPDATE notes
                SET folder = ?, relative_path = ?, updated_at = datetime('now')
                WHERE id = ?;
                """,
                (event.to_folder.value, event.new_relative_path, event.note_id.value),
            )

    def handle_note_archived(self, event: NoteArchivedEvent) -> None:
        """Projects archival of note."""
        with self._conn_mgr.get_connection() as conn:
            conn.execute(
                """
                UPDATE notes
                SET folder = ?, relative_path = ?, updated_at = datetime('now')
                WHERE id = ?;
                """,
                (event.to_folder.value, event.new_relative_path, event.note_id.value),
            )

    def handle_note_unarchived(self, event: NoteUnarchivedEvent) -> None:
        """Projects restoration from archive strictly to inbox/."""
        with self._conn_mgr.get_connection() as conn:
            conn.execute(
                """
                UPDATE notes
                SET folder = ?, relative_path = ?, updated_at = datetime('now')
                WHERE id = ?;
                """,
                (event.to_folder.value, event.new_relative_path, event.note_id.value),
            )

    def handle_note_slug_renamed(self, event: NoteSlugRenamedEvent) -> None:
        """Projects slug rename and relative path change."""
        with self._conn_mgr.get_connection() as conn:
            conn.execute(
                """
                UPDATE notes
                SET slug = ?, relative_path = ?, updated_at = datetime('now')
                WHERE id = ?;
                """,
                (event.new_slug.value, event.new_relative_path, event.note_id.value),
            )

    def delete_note(self, note_id: NoteId) -> None:
        """Deletes note from read model."""
        with self._conn_mgr.get_connection() as conn:
            conn.execute("DELETE FROM notes WHERE id = ?;", (note_id.value,))

    def project_canvas(self, canvas: CanvasMap) -> None:
        """Projects a canvas map into read model."""
        with self._conn_mgr.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO canvas_maps (slug, title, relative_path, language)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    title=excluded.title,
                    relative_path=excluded.relative_path,
                    language=excluded.language;
                """,
                (canvas.slug.value, canvas.title, canvas.relative_path, canvas.language.value),
            )

            conn.execute("DELETE FROM canvas_nodes WHERE canvas_slug = ?;", (canvas.slug.value,))
            for node in canvas.nodes:
                conn.execute(
                    "INSERT INTO canvas_nodes (id, canvas_slug, type, file, text) VALUES (?, ?, ?, ?, ?);",
                    (node.id, canvas.slug.value, node.type, node.file, node.text),
                )

            conn.execute("DELETE FROM canvas_edges WHERE canvas_slug = ?;", (canvas.slug.value,))
            for edge in canvas.edges:
                conn.execute(
                    "INSERT INTO canvas_edges (id, canvas_slug, from_node, to_node, label) VALUES (?, ?, ?, ?, ?);",
                    (edge.id, canvas.slug.value, edge.from_node, edge.to_node, edge.label),
                )

    def rebuild_vault(self, notes: list[Note], canvases: list[CanvasMap]) -> None:
        """Wipes and completely repopulates all tables from filesystem aggregates."""
        with self._conn_mgr.get_connection() as conn:
            conn.execute("DELETE FROM notes;")
            conn.execute("DELETE FROM canvas_maps;")

        for note in notes:
            self.project_note(note=note)

        for canvas in canvases:
            self.project_canvas(canvas=canvas)
