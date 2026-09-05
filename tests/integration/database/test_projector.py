"""Integration tests for SQLite domain event projector."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from slipbox.domain.enums import SupportedLanguage, VaultFolder
from slipbox.domain.events import (
    NotePromotedEvent,
    NoteUnarchivedEvent,
)
from slipbox.domain.models import (
    GlossaryEntry,
    LinkEntry,
    Note,
    NoteBody,
    NoteMetadata,
)
from slipbox.domain.value_objects import (
    NoteAbstract,
    NoteId,
    Slug,
    Tag,
    TimestampDate,
    Wikilink,
)
from slipbox.infrastructure.database.connection import DatabaseConnectionManager
from slipbox.infrastructure.database.projector import SQLiteEventProjector
from slipbox.infrastructure.database.schema import initialize_schema


def create_note_aggregate(
    note_id_str: str = "20260530121554",
    title: str = "Estado",
    slug_str: str = "estado",
    folder: VaultFolder = VaultFolder.INBOX,
) -> Note:
    metadata = NoteMetadata(
        id=NoteId(value=note_id_str),
        title=title,
        abstract=NoteAbstract(
            value="Conceito juridico de pessoa publica dotada de territorio e povo soberano com poder politico soberano."
        ),
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[Tag(value="direito"), Tag(value="teoria")],
        alias=["State"],
    )
    body = NoteBody(
        raw_text=f"# {title}\n\nCorpo.",
        h1_title=title,
        h1_subtitle=None,
        prose="Corpo.",
        link_entries=[LinkEntry(target=Wikilink.parse(raw="[[20260530122128.governo]]"), description="orgao")],
        glossary_entries=[GlossaryEntry(term=Wikilink.parse(raw="[[Soberania]]"), definition="poder originario")],
    )

    return Note(metadata=metadata, body=body, slug=Slug(value=slug_str), folder=folder)


def test_projector_inserts_note_and_relations(tmp_path: Path) -> None:
    # Arrange
    manager = DatabaseConnectionManager(db_path=tmp_path / ".slipbox.db")
    with manager.get_connection() as conn:
        initialize_schema(connection=conn)
    projector = SQLiteEventProjector(connection_manager=manager)
    note = create_note_aggregate()

    # Act
    projector.project_note(note=note)

    # Assert
    with manager.get_connection() as conn:
        cursor = conn.cursor()
        row = cursor.execute(
            "SELECT id, slug, folder, relative_path FROM notes WHERE id = ?", (note.metadata.id.value,)
        ).fetchone()
        assert row is not None
        assert row[0] == "20260530121554"
        assert row[1] == "estado"
        assert row[2] == "inbox"
        assert row[3] == "inbox/20260530121554.estado.md"

        # Check tags
        tags = [
            r[0]
            for r in cursor.execute("SELECT tag FROM note_tags WHERE note_id = ?", (note.metadata.id.value,)).fetchall()
        ]
        assert set(tags) == {"direito", "teoria"}

        # Check link
        links = cursor.execute(
            "SELECT target, is_file FROM note_links WHERE source_id = ?", (note.metadata.id.value,)
        ).fetchall()
        assert len(links) == 1
        assert links[0][0] == "20260530122128.governo"
        assert links[0][1] == 1


def test_projector_handles_promoted_and_unarchived_events(tmp_path: Path) -> None:
    # Arrange
    manager = DatabaseConnectionManager(db_path=tmp_path / ".slipbox.db")
    with manager.get_connection() as conn:
        initialize_schema(connection=conn)
    projector = SQLiteEventProjector(connection_manager=manager)
    note = create_note_aggregate(folder=VaultFolder.INBOX)
    projector.project_note(note=note)

    # Act: Promote
    promoted_event = NotePromotedEvent(
        note_id=note.metadata.id,
        slug=note.slug,
        from_folder=VaultFolder.INBOX,
        to_folder=VaultFolder.NOTES,
        old_relative_path="inbox/20260530121554.estado.md",
        new_relative_path="notes/20260530121554.estado.md",
        timestamp=datetime.now(UTC),
    )
    projector.handle_note_promoted(event=promoted_event)

    # Assert promoted
    with manager.get_connection() as conn:
        row = (
            conn.cursor()
            .execute("SELECT folder, relative_path FROM notes WHERE id = ?", (note.metadata.id.value,))
            .fetchone()
        )
        assert row[0] == "notes"
        assert row[1] == "notes/20260530121554.estado.md"

    # Act: Unarchive strictly to inbox
    unarchived_event = NoteUnarchivedEvent(
        note_id=note.metadata.id,
        slug=note.slug,
        from_folder=VaultFolder.ARCHIVE,
        to_folder=VaultFolder.INBOX,
        old_relative_path="archive/20260530121554.estado.md",
        new_relative_path="inbox/20260530121554.estado.md",
        timestamp=datetime.now(UTC),
    )
    projector.handle_note_unarchived(event=unarchived_event)

    # Assert unarchived
    with manager.get_connection() as conn:
        row = (
            conn.cursor()
            .execute("SELECT folder, relative_path FROM notes WHERE id = ?", (note.metadata.id.value,))
            .fetchone()
        )
        assert row[0] == "inbox"
        assert row[1] == "inbox/20260530121554.estado.md"
