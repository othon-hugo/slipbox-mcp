"""Unit tests for domain events."""

from __future__ import annotations

from datetime import UTC, datetime

from slipbox.domain.enums import VaultFolder
from slipbox.domain.events import (
    NoteCreatedEvent,
    NotePromotedEvent,
    NoteSlugRenamedEvent,
    NoteUnarchivedEvent,
)
from slipbox.domain.value_objects import NoteId, Slug


def test_note_created_event_attributes() -> None:
    # Arrange & Act
    event = NoteCreatedEvent(
        note_id=NoteId(value="20260530121554"),
        slug=Slug(value="estado"),
        folder=VaultFolder.INBOX,
        relative_path="inbox/20260530121554.estado.md",
        timestamp=datetime.now(UTC),
    )

    # Assert
    assert event.note_id.value == "20260530121554"
    assert event.slug.value == "estado"
    assert event.folder == VaultFolder.INBOX
    assert event.relative_path == "inbox/20260530121554.estado.md"


def test_note_promoted_event_attributes() -> None:
    # Arrange & Act
    event = NotePromotedEvent(
        note_id=NoteId(value="20260530121554"),
        slug=Slug(value="estado"),
        from_folder=VaultFolder.INBOX,
        to_folder=VaultFolder.NOTES,
        old_relative_path="inbox/20260530121554.estado.md",
        new_relative_path="notes/20260530121554.estado.md",
        timestamp=datetime.now(UTC),
    )

    # Assert
    assert event.from_folder == VaultFolder.INBOX
    assert event.to_folder == VaultFolder.NOTES
    assert event.new_relative_path == "notes/20260530121554.estado.md"


def test_note_unarchived_event_targets_strictly_inbox() -> None:
    # Arrange & Act
    event = NoteUnarchivedEvent(
        note_id=NoteId(value="20260530121554"),
        slug=Slug(value="estado"),
        from_folder=VaultFolder.ARCHIVE,
        to_folder=VaultFolder.INBOX,
        old_relative_path="archive/20260530121554.estado.md",
        new_relative_path="inbox/20260530121554.estado.md",
        timestamp=datetime.now(UTC),
    )

    # Assert
    assert event.from_folder == VaultFolder.ARCHIVE
    assert event.to_folder == VaultFolder.INBOX


def test_note_slug_renamed_event_tracks_paths_and_refactoring() -> None:
    # Arrange & Act
    event = NoteSlugRenamedEvent(
        note_id=NoteId(value="20260530121554"),
        old_slug=Slug(value="estado-antigo"),
        new_slug=Slug(value="estado-novo"),
        old_relative_path="notes/20260530121554.estado-antigo.md",
        new_relative_path="notes/20260530121554.estado-novo.md",
        affected_references_count=7,
        timestamp=datetime.now(UTC),
    )

    # Assert
    assert event.old_slug.value == "estado-antigo"
    assert event.new_slug.value == "estado-novo"
    assert event.affected_references_count == 7
