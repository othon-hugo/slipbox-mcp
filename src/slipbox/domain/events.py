"""Domain events emitted during Zettelkasten lifecycle transitions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from slipbox.domain.enums import VaultFolder
from slipbox.domain.value_objects import NoteId, Slug


@dataclass(frozen=True)
class NoteCreatedEvent:
    """Emitted when a new fleeting note is created in inbox/."""

    note_id: NoteId
    slug: Slug
    folder: VaultFolder
    relative_path: str
    timestamp: datetime


@dataclass(frozen=True)
class NotePromotedEvent:
    """Emitted when a fleeting note is promoted to permanent in notes/."""

    note_id: NoteId
    slug: Slug
    from_folder: VaultFolder
    to_folder: VaultFolder
    old_relative_path: str
    new_relative_path: str
    timestamp: datetime


@dataclass(frozen=True)
class NoteDemotedEvent:
    """Emitted when a permanent note is returned to inbox/."""

    note_id: NoteId
    slug: Slug
    from_folder: VaultFolder
    to_folder: VaultFolder
    old_relative_path: str
    new_relative_path: str
    timestamp: datetime


@dataclass(frozen=True)
class NoteArchivedEvent:
    """Emitted when a note is moved to archive/."""

    note_id: NoteId
    slug: Slug
    from_folder: VaultFolder
    to_folder: VaultFolder
    old_relative_path: str
    new_relative_path: str
    timestamp: datetime


@dataclass(frozen=True)
class NoteUnarchivedEvent:
    """Emitted when a note is restored from archive/ strictly to inbox/."""

    note_id: NoteId
    slug: Slug
    from_folder: VaultFolder
    to_folder: VaultFolder
    old_relative_path: str
    new_relative_path: str
    timestamp: datetime


@dataclass(frozen=True)
class NoteSlugRenamedEvent:
    """Emitted when a note's filename slug is renamed and references refactored."""

    note_id: NoteId
    old_slug: Slug
    new_slug: Slug
    old_relative_path: str
    new_relative_path: str
    affected_references_count: int
    timestamp: datetime
