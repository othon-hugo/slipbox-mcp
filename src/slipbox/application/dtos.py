"""Data Transfer Objects and standard response contracts for Slipbox tools."""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

from slipbox.domain.enums import SupportedLanguage
from slipbox.domain.models import Note
from slipbox.domain.repositories import NoteRepository
from slipbox.domain.value_objects import NoteId, Slug

T = TypeVar("T")


class ValidationErrorDetail(BaseModel):
    """Structured detail of a single rejected field or invariant."""

    field: str
    rejected_value: Any
    rule: str
    message: str


class ToolResult(BaseModel, Generic[T]):
    """Standard response envelope returned by all MCP tools."""

    success: bool
    data: T | None = None
    validation_errors: list[ValidationErrorDetail] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    actionable_hint: str | None = None


class CreateNoteDTO(BaseModel):
    """Input payload for creating a new fleeting note in inbox/."""

    title: str
    subtitle: str | None = None
    abstract: str | None = None
    body: str = ""
    language: SupportedLanguage = SupportedLanguage.PT
    tags: list[str] = Field(default_factory=list)
    alias: list[str] = Field(default_factory=list)
    link_block: dict[str, str] = Field(default_factory=dict)
    glossary_block: dict[str, str] = Field(default_factory=dict)


class NoteDTO(BaseModel):
    """Serialisable representation of a Note aggregate root."""

    id: str
    slug: str
    title: str
    abstract: str | None = None
    date: str
    language: str
    tags: list[str] = Field(default_factory=list)
    alias: list[str] = Field(default_factory=list)
    folder: str
    relative_path: str
    h1_title: str
    h1_subtitle: str | None = None
    body: str
    link_entries: list[dict[str, str]] = Field(default_factory=list)
    glossary_entries: list[dict[str, str]] = Field(default_factory=list)

    @classmethod
    def from_model(cls, note: Note) -> NoteDTO:
        """Converts a domain Note aggregate into NoteDTO."""
        return cls(
            id=note.metadata.id.value,
            slug=note.slug.value,
            title=note.metadata.title,
            abstract=note.metadata.abstract.value if note.metadata.abstract else None,
            date=note.metadata.date.value,
            language=note.metadata.language.value,
            tags=[t.value for t in note.metadata.tags],
            alias=note.metadata.alias,
            folder=note.folder.value,
            relative_path=note.relative_path,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            body=note.body.prose,
            link_entries=[
                {"target": entry.target.target, "description": entry.description} for entry in note.body.link_entries
            ],
            glossary_entries=[
                {"term": entry.term.target, "definition": entry.definition} for entry in note.body.glossary_entries
            ],
        )


def resolve_note_identifier(identifier: str, repository: NoteRepository) -> Note:
    """Disambiguates a loose identifier (NoteId, path, or slug) into a single Note."""
    clean = identifier.strip().rstrip(".md")

    # 1. Match by 14-digit NoteId
    if len(clean) == 14 and clean.isdigit():
        note = repository.find_by_id(note_id=NoteId(value=clean))
        if note:
            return note
        raise ValueError(f"Note not found with ID: '{clean}'")

    # 2. Match by relative path
    note = repository.find_by_relative_path(relative_path=identifier)
    if note:
        return note

    # 3. Match by slug (with collision check)
    slug = Slug(value=clean.split(".")[-1] if "." in clean else clean)
    matches = repository.find_by_slug(slug=slug)

    if len(matches) == 1:
        return matches[0]

    if len(matches) > 1:
        candidates = ", ".join(f"'{n.metadata.id.value}' ({n.relative_path})" for n in matches)
        raise ValueError(
            f"Ambiguous identifier '{identifier}': matched {len(matches)} notes [{candidates}]. "
            f"Please specify the explicit 14-digit NoteId."
        )

    raise ValueError(f"Note not found with identifier: '{identifier}'")
