"""
Domain models for Slipbox notes, search parameters, and vault operations.
"""

from enum import Enum
from typing import Any, Final

from pydantic import BaseModel, Field

# [Enums & Constants]


class NoteFolder(str, Enum):
    """Target directory within the Slipbox."""

    INBOX = "inbox"
    NOTES = "notes"
    MAPS = "maps"
    ARCHIVE = "archive"
    ALL = "all"


class SearchBlockTarget(str, Enum):
    """Specifies which section of the note to query."""

    ALL = "all"
    BODY_ONLY = "body_only"
    LINK_BLOCK_ONLY = "link_block_only"
    GLOSSARY_BLOCK_ONLY = "glossary_block_only"


class TagMatchMode(str, Enum):
    """Determines how multiple tags are combined in search."""

    ANY = "any"
    ALL = "all"


# [Domain Models]


class NoteFrontmatter(BaseModel):
    """YAML metadata header of a Slipbox note."""

    id: str = Field(
        ...,
        description="Unique timestamp identifier in AAAAMMDDHHMMSS format.",
    )
    title: str = Field(
        ...,
        description="Concise note title without subtitle.",
    )
    date: str = Field(
        ...,
        description="Formatted creation timestamp (AAAA-MM-DD HH:MM:SS).",
    )
    language: str = Field(
        default="pt",
        description="Language code of the note (e.g. 'pt', 'en').",
    )
    tags: list[str] = Field(
        default_factory=list,
        description="Taxonomic tags representing broad knowledge categories.",
    )
    alias: list[str] = Field(
        default_factory=list,
        description="Alternative names or cross-lingual titles.",
    )


class SearchMatchSnippet(BaseModel):
    """Contextual excerpt showing where a search term matched."""

    line_number: int = Field(
        ...,
        description="1-based line number of the matching text.",
    )
    text: str = Field(
        ...,
        description="The content of the matching line with context.",
    )
    match_start: int = Field(
        ...,
        description="Character index where the match starts in the line.",
    )
    match_end: int = Field(
        ...,
        description="Character index where the match ends in the line.",
    )


class NoteDocument(BaseModel):
    """Fully parsed representation of a Slipbox markdown note."""

    id: str
    slug: str
    folder: str
    relative_path: str
    absolute_path: str
    frontmatter: NoteFrontmatter
    raw_content: str
    h1_title: str
    h1_subtitle: str | None = None
    body: str = ""
    link_block_raw: str | None = None
    glossary_block_raw: str | None = None
    wikilinks: list[str] = Field(default_factory=list)
    char_count: int = 0
    is_valid_zettelkasten: bool = True
    validation_errors: list[str] = Field(default_factory=list)


class SearchFilter(BaseModel):
    """Parameters for granular note querying."""

    query: str | None = Field(
        default=None,
        description="Text query or regular expression to search for.",
    )
    is_regex: bool = Field(
        default=False,
        description="Treat query as a regular expression pattern.",
    )
    folder: NoteFolder = Field(
        default=NoteFolder.ALL,
        description="Folder to restrict search to.",
    )
    language: str | None = Field(
        default=None,
        description="Filter by language code (e.g. 'pt', 'en').",
    )
    tags: list[str] | None = Field(
        default=None,
        description="Filter by tags.",
    )
    tag_match_mode: TagMatchMode = Field(
        default=TagMatchMode.ANY,
        description="Match any tag (OR) or all tags (AND).",
    )
    date_from: str | None = Field(
        default=None,
        description="Filter notes on or after date (YYYY-MM-DD or YYYYMMDDHHMMSS).",
    )
    date_to: str | None = Field(
        default=None,
        description="Filter notes on or before date (YYYY-MM-DD or YYYYMMDDHHMMSS).",
    )
    block_target: SearchBlockTarget = Field(
        default=SearchBlockTarget.ALL,
        description="Restrict text search to specific note sections.",
    )
    links_to: str | None = Field(
        default=None,
        description="Find notes that link to this concept (backlinks).",
    )
    links_from: str | None = Field(
        default=None,
        description="Find notes referenced by this note ID or path.",
    )
    orphans_only: bool = Field(
        default=False,
        description="Find notes with zero incoming and outgoing links.",
    )
    limit: int = Field(
        default=50,
        ge=1,
        le=500,
        description="Maximum number of results to return.",
    )
    offset: int = Field(
        default=0,
        ge=0,
        description="Number of results to skip for pagination.",
    )


class NoteSearchResult(BaseModel):
    """Condensed summary of a note matching search criteria."""

    id: str
    title: str
    folder: str
    relative_path: str
    language: str
    tags: list[str]
    snippets: list[SearchMatchSnippet] = Field(default_factory=list)
    char_count: int
    wikilinks_count: int


class SearchResults(BaseModel):
    """Paginated collection of search results."""

    total: int
    limit: int
    offset: int
    results: list[NoteSearchResult]


class CreateNoteInput(BaseModel):
    """Payload for creating a new Slipbox note strictly inside inbox/."""

    title: str = Field(
        ...,
        description="Short title for frontmatter and H1.",
    )
    subtitle: str | None = Field(
        default=None,
        description="Optional subtitle to complement the H1 header.",
    )
    body: str = Field(
        default="",
        description="Main explanatory prose of the note.",
    )
    language: str = Field(
        default="pt",
        description="Language code ('pt', 'en', etc.).",
    )
    tags: list[str] | None = Field(
        default=None,
        description="List of taxonomic tags.",
    )
    alias: list[str] | None = Field(
        default=None,
        description="List of alternative aliases.",
    )
    link_block: dict[str, str] | list[str] | str | None = Field(
        default=None,
        description="Connected concepts for the link-block (dict of target -> connection description).",
    )
    glossary_block: dict[str, str] | list[str] | str | None = Field(
        default=None,
        description="Vocabulary entries for the glossary-block (dict of term -> definition).",
    )


class LinkNotesInput(BaseModel):
    """Payload for linking two notes or a note to a concept placeholder."""

    source_id_or_path: str = Field(
        ...,
        description="Note to add the link FROM (timestamp ID, filename, or relative path).",
    )
    target_slug_or_id: str = Field(
        ...,
        description="Note or concept to link TO (or placeholder if it does not exist yet).",
    )
    description: str = Field(
        ...,
        description="Nature or explanation of the conceptual connection.",
    )
    bidirectional: bool = Field(
        default=False,
        description="If True, also attempt to add a reverse link in the target note.",
    )
    block_type: str = Field(
        default="link-block",
        description="Target backmatter block: 'link-block' or 'glossary-block'.",
    )


class UnlinkNotesInput(BaseModel):
    """Payload for unlinking a concept or note from a note's backmatter."""

    source_id_or_path: str = Field(
        ...,
        description="Note to remove the link FROM (timestamp ID, filename, or relative path).",
    )
    target_slug_or_id: str = Field(
        ...,
        description="Note or concept wikilink target to unlink.",
    )
    bidirectional: bool = Field(
        default=False,
        description="If True, also attempt to remove the reverse link in the target note.",
    )
    block_type: str = Field(
        default="link-block",
        description="Target backmatter block: 'link-block' or 'glossary-block'.",
    )


class CanvasNode(BaseModel):
    """A node inside an Obsidian JSON Canvas 1.0 file."""

    id: str = Field(..., description="Unique node identifier.")
    type: str = Field(..., description="Node type: 'text', 'file', 'link', or 'group'.")
    x: int = Field(..., description="X coordinate in pixels.")
    y: int = Field(..., description="Y coordinate in pixels.")
    width: int = Field(..., description="Width in pixels.")
    height: int = Field(..., description="Height in pixels.")
    color: str | None = Field(default=None, description="Optional color preset (1-6) or hex.")
    text: str | None = Field(default=None, description="Markdown content for 'text' nodes.")
    file: str | None = Field(default=None, description="Relative vault path for 'file' nodes.")
    subpath: str | None = Field(default=None, description="Optional heading or block in file.")
    url: str | None = Field(default=None, description="URL for 'link' nodes.")
    label: str | None = Field(default=None, description="Label for 'group' nodes.")
    background: str | None = Field(default=None, description="Background image path for group nodes.")
    backgroundStyle: str | None = Field(default=None, description="Background style for group nodes.")


class CanvasEdge(BaseModel):
    """A directed edge connecting two nodes in an Obsidian Canvas."""

    id: str = Field(..., description="Unique edge identifier.")
    fromNode: str = Field(..., description="Source node ID.")
    fromSide: str = Field(default="right", description="Source anchor side: 'top', 'right', 'bottom', 'left'.")
    toNode: str = Field(..., description="Target node ID.")
    toSide: str = Field(default="left", description="Target anchor side: 'top', 'right', 'bottom', 'left'.")
    fromEnd: str | None = Field(default=None, description="Source endpoint style: 'none' or 'arrow'.")
    toEnd: str | None = Field(default="arrow", description="Target endpoint style: 'none' or 'arrow'.")
    color: str | None = Field(default=None, description="Optional color preset (1-6) or hex.")
    label: str | None = Field(default=None, description="Optional edge label.")


class CanvasDocument(BaseModel):
    """Complete representation of an Obsidian JSON Canvas 1.0 file."""

    nodes: list[CanvasNode] = Field(default_factory=list)
    edges: list[CanvasEdge] = Field(default_factory=list)


class CreateCanvasInput(BaseModel):
    """Payload for creating a new Obsidian Canvas map."""

    title: str = Field(
        ...,
        description="Human-readable title for the canvas.",
    )
    nodes: list[dict[str, Any]] = Field(
        default_factory=list,
        description="List of node dictionaries conforming to JSON Canvas 1.0.",
    )
    edges: list[dict[str, Any]] | None = Field(
        default=None,
        description="Optional list of edge dictionaries conforming to JSON Canvas 1.0.",
    )
    language: str = Field(
        default="pt",
        description="Language code for the canvas.",
    )
    tags: list[str] | None = Field(
        default=None,
        description="Optional taxonomic tags for the canvas.",
    )


class TagCount(BaseModel):
    """Occurrence count for a single taxonomic tag."""

    tag: str
    count: int


class VaultStats(BaseModel):
    """Global metrics and taxonomy breakdown of the Slipbox."""

    total_notes: int
    inbox_count: int
    notes_count: int
    archive_count: int = 0
    maps_count: int
    tags_count: int
    unique_tags: list[TagCount] = Field(default_factory=list)
    languages: dict[str, int]
    orphan_count: int
    avg_char_count: float


class BacklinkItem(BaseModel):
    """Incoming connection from another note."""

    source_id: str
    source_title: str
    source_relative_path: str
    source_folder: str
    target_ref: str
    description: str | None = None
    block_type: str


class OutgoingLinkItem(BaseModel):
    """Outgoing connection or concept placeholder referenced by a note."""

    target_ref: str
    target_id: str | None = None
    target_title: str | None = None
    target_relative_path: str | None = None
    target_folder: str | None = None
    description: str | None = None
    block_type: str
    is_resolved: bool = False


class NoteLintReport(BaseModel):
    """Structural linting and integrity analysis for a note."""

    id: str
    title: str
    relative_path: str
    folder: str
    is_valid_for_promotion: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    link_count: int = 0
    glossary_count: int = 0


class RenameNoteInput(BaseModel):
    """Input payload for renaming a note and updating references."""

    note_id_or_path: str
    new_title: str
    new_slug: str | None = None
    update_references: bool = True


__all__: Final[list[str]] = [
    "BacklinkItem",
    "CanvasDocument",
    "CanvasEdge",
    "CanvasNode",
    "CreateCanvasInput",
    "CreateNoteInput",
    "LinkNotesInput",
    "NoteDocument",
    "NoteFolder",
    "NoteFrontmatter",
    "NoteLintReport",
    "NoteSearchResult",
    "OutgoingLinkItem",
    "RenameNoteInput",
    "SearchBlockTarget",
    "SearchFilter",
    "SearchMatchSnippet",
    "SearchResults",
    "TagCount",
    "TagMatchMode",
    "UnlinkNotesInput",
    "VaultStats",
]
