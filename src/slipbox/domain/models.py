"""Aggregate roots, entities, and data structures for Slipbox domain."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from slipbox.domain.enums import SupportedLanguage, VaultFolder
from slipbox.domain.value_objects import (
    NoteAbstract,
    NoteId,
    Slug,
    Tag,
    TimestampDate,
    Wikilink,
)

CANVAS_FOLDER: Final[str] = "maps"
CANVAS_EXTENSION: Final[str] = ".canvas"
MARKDOWN_EXTENSION: Final[str] = ".md"


@dataclass(frozen=True)
class LinkEntry:
    """A connection entry in the link-block."""

    target: Wikilink
    description: str


@dataclass(frozen=True)
class GlossaryEntry:
    """A conceptual entry in the glossary-block."""

    term: Wikilink
    definition: str


@dataclass(frozen=True)
class NoteMetadata:
    """Frontmatter YAML metadata model."""

    id: NoteId
    title: str
    abstract: NoteAbstract | None
    date: TimestampDate
    language: SupportedLanguage = SupportedLanguage.PT
    tags: list[Tag] = field(default_factory=list)
    alias: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class NoteBody:
    """Structured body of a Zettelkasten note."""

    raw_text: str
    h1_title: str
    h1_subtitle: str | None
    prose: str
    link_entries: list[LinkEntry] = field(default_factory=list)
    glossary_entries: list[GlossaryEntry] = field(default_factory=list)


@dataclass(frozen=True)
class Note:
    """Aggregate Root representing a Zettelkasten note file."""

    metadata: NoteMetadata
    body: NoteBody
    slug: Slug
    folder: VaultFolder

    @property
    def filename(self) -> str:
        """Physical filename on disk: YYYYMMDDHHMMSS.slug.md."""
        return f"{self.metadata.id.value}.{self.slug.value}{MARKDOWN_EXTENSION}"

    @property
    def relative_path(self) -> str:
        """Normalized relative path from vault root: folder/YYYYMMDDHHMMSS.slug.md."""
        return f"{self.folder.value}/{self.filename}"

    @property
    def is_permanent(self) -> bool:
        """Checks if the note resides in the permanent notes folder."""
        return self.folder == VaultFolder.NOTES

    @property
    def is_inbox(self) -> bool:
        """Checks if the note resides in the fleeting inbox folder."""
        return self.folder == VaultFolder.INBOX

    @property
    def is_archived(self) -> bool:
        """Checks if the note resides in the archive folder."""
        return self.folder == VaultFolder.ARCHIVE


@dataclass(frozen=True)
class CanvasNode:
    """Node in an Obsidian JSON Canvas 1.0 map."""

    id: str
    type: str
    text: str | None = None
    file: str | None = None
    x: int = 0
    y: int = 0
    width: int = 250
    height: int = 150
    color: str | None = None


@dataclass(frozen=True)
class CanvasEdge:
    """Edge in an Obsidian JSON Canvas 1.0 map."""

    id: str
    from_node: str
    to_node: str
    label: str | None = None


@dataclass(frozen=True)
class CanvasMap:
    """Aggregate Root representing an Obsidian JSON Canvas map."""

    title: str
    slug: Slug
    nodes: list[CanvasNode] = field(default_factory=list)
    edges: list[CanvasEdge] = field(default_factory=list)
    language: SupportedLanguage = SupportedLanguage.PT
    tags: list[Tag] = field(default_factory=list)
    id: NoteId | None = None

    @property
    def filename(self) -> str:
        """Physical filename: [id.]slug.canvas."""
        if self.id:
            return f"{self.id.value}.{self.slug.value}{CANVAS_EXTENSION}"
        return f"{self.slug.value}{CANVAS_EXTENSION}"

    @property
    def relative_path(self) -> str:
        """Normalized relative path: maps/filename."""
        return f"{CANVAS_FOLDER}/{self.filename}"
