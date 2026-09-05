"""Abstract repository protocols for Note and Canvas aggregates."""

from __future__ import annotations

from typing import Protocol

from slipbox.domain.enums import VaultFolder
from slipbox.domain.models import CanvasMap, Note
from slipbox.domain.value_objects import NoteId, Slug


class NoteRepository(Protocol):
    """Port for Note persistence and lookup operations."""

    def find_by_id(self, note_id: NoteId) -> Note | None:
        """Finds a note by its 14-digit immutable identifier."""
        ...

    def find_by_relative_path(self, relative_path: str) -> Note | None:
        """Finds a note by its normalized vault-relative path."""
        ...

    def find_by_slug(self, slug: Slug) -> list[Note]:
        """Finds all notes matching a given slug across vault folders."""
        ...

    def note_exists(self, target: str) -> bool:
        """Checks if a file reference (e.g. YYYYMMDDHHMMSS.slug) exists anywhere in vault."""
        ...

    def save(self, note: Note) -> None:
        """Persists a note to its designated folder."""
        ...

    def move(self, note: Note, destination: VaultFolder) -> Note:
        """Moves a note to a new vault folder."""
        ...

    def delete(self, note: Note) -> None:
        """Removes a note from the vault."""
        ...

    def list_all(self, folder: VaultFolder | None = None) -> list[Note]:
        """Lists all notes, optionally filtered by folder."""
        ...


class CanvasRepository(Protocol):
    """Port for CanvasMap persistence and lookup operations."""

    def find_by_slug(self, slug: Slug) -> CanvasMap | None:
        """Finds a canvas map by its slug."""
        ...

    def save(self, canvas: CanvasMap) -> None:
        """Persists a canvas map to maps/."""
        ...

    def list_all(self) -> list[CanvasMap]:
        """Lists all canvas maps in maps/."""
        ...
