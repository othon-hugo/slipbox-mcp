"""
Domain models for Slipbox notes, search parameters, and vault operations.
"""

from enum import Enum
from typing import Final

from pydantic import BaseModel, Field

# [Enums & Constants]


class NoteFolder(str, Enum):
    """Target directory within the Slipbox."""

    INBOX = "inbox"
    NOTES = "notes"
    MAPS = "maps"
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
    lang: str = Field(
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
    lang: str | None = Field(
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
    lang: str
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
    """Payload for creating a new Slipbox note."""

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
    folder: str = Field(
        default="inbox",
        description="Destination folder ('inbox' or 'notes').",
    )
    lang: str = Field(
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
    link_block: list[str] | str | None = Field(
        default=None,
        description="Connected concepts for the link-block.",
    )
    glossary_block: list[str] | str | None = Field(
        default=None,
        description="Vocabulary entries for the glossary-block.",
    )
    id: str | None = Field(
        default=None,
        description="Custom timestamp ID (auto-generated if omitted).",
    )
    slug: str | None = Field(
        default=None,
        description="Custom slug in kebab-case (auto-generated from title if omitted).",
    )
    overwrite: bool = Field(
        default=False,
        description="Allow overwriting if an identical filename exists.",
    )


class UpdateNoteInput(BaseModel):
    """Payload for updating an existing note while preserving integrity."""

    note_id_or_path: str = Field(
        ...,
        description="Timestamp ID, filename, or relative path of the note.",
    )
    title: str | None = Field(
        default=None,
        description="Updated title (will update frontmatter and H1).",
    )
    subtitle: str | None = Field(
        default=None,
        description="Updated subtitle for H1.",
    )
    body: str | None = Field(
        default=None,
        description="Replaces the body content if provided.",
    )
    append_body: str | None = Field(
        default=None,
        description="Appends text to the existing body.",
    )
    tags: list[str] | None = Field(
        default=None,
        description="Replaces tags list if provided.",
    )
    append_tags: list[str] | None = Field(
        default=None,
        description="Adds new tags to existing tags without duplicating.",
    )
    alias: list[str] | None = Field(
        default=None,
        description="Replaces alias list if provided.",
    )
    lang: str | None = Field(
        default=None,
        description="Updated language code.",
    )
    link_block: list[str] | str | None = Field(
        default=None,
        description="Replaces the entire link-block content.",
    )
    append_links: list[str] | None = Field(
        default=None,
        description="Appends new connection entries to the link-block.",
    )
    glossary_block: list[str] | str | None = Field(
        default=None,
        description="Replaces the entire glossary-block content.",
    )
    append_glossary: list[str] | None = Field(
        default=None,
        description="Appends new glossary entries to the glossary-block.",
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
    maps_count: int
    tags_count: int
    unique_tags: list[TagCount] = Field(default_factory=list)
    languages: dict[str, int]
    orphan_count: int
    avg_char_count: float


__all__: Final[list[str]] = [
    "CreateNoteInput",
    "NoteDocument",
    "NoteFolder",
    "NoteFrontmatter",
    "NoteSearchResult",
    "SearchBlockTarget",
    "SearchFilter",
    "SearchMatchSnippet",
    "SearchResults",
    "TagCount",
    "TagMatchMode",
    "UpdateNoteInput",
    "VaultStats",
]
