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
    error: str | None = None
    validation_errors: list[ValidationErrorDetail] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    actionable_hint: str | None = None

    def to_mcp_dict(self) -> dict[str, Any]:
        """Serializes ToolResult compactly, omitting null and empty default fields."""
        payload = self.model_dump(exclude_none=True, exclude_defaults=True)
        payload["success"] = self.success
        return payload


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
            link_entries=[{"target": entry.target.target, "description": entry.description} for entry in note.body.link_entries],
            glossary_entries=[{"term": entry.term.target, "definition": entry.definition} for entry in note.body.glossary_entries],
        )


class NoteMutationSummaryDTO(BaseModel):
    """Compact response representation for note mutation tools (omits full prose body)."""

    id: str
    slug: str
    title: str
    folder: str
    relative_path: str
    links_count: int
    glossary_count: int
    body_chars: int
    changed: dict[str, Any] | None = None

    @classmethod
    def from_model(cls, note: Note, changed: dict[str, Any] | None = None) -> NoteMutationSummaryDTO:
        """Builds a compact mutation summary from a Note aggregate."""
        return cls(
            id=note.metadata.id.value,
            slug=note.slug.value,
            title=note.metadata.title,
            folder=note.folder.value,
            relative_path=note.relative_path,
            links_count=len(note.body.link_entries),
            glossary_count=len(note.body.glossary_entries),
            body_chars=len(note.body.prose.strip()),
            changed=changed,
        )

    @classmethod
    def from_note_dto(cls, dto: NoteDTO, changed: dict[str, Any] | None = None) -> NoteMutationSummaryDTO:
        """Builds a compact mutation summary from a full NoteDTO."""
        return cls(
            id=dto.id,
            slug=dto.slug,
            title=dto.title,
            folder=dto.folder,
            relative_path=dto.relative_path,
            links_count=len(dto.link_entries),
            glossary_count=len(dto.glossary_entries),
            body_chars=len(dto.body.strip()),
            changed=changed,
        )


def resolve_note_identifier(identifier: str, repository: NoteRepository) -> Note:
    """Disambiguates a loose identifier (NoteId, path, or slug) into a single Note."""
    clean = identifier.strip().removesuffix(".md")

    if len(clean) == 14 and clean.isdigit():
        return _resolve_by_note_id(note_id_str=clean, repository=repository)

    note = repository.find_by_relative_path(relative_path=identifier)
    if note:
        return note

    return _resolve_by_slug(clean_slug=clean, identifier=identifier, repository=repository)


def _resolve_by_note_id(note_id_str: str, repository: NoteRepository) -> Note:
    note = repository.find_by_id(note_id=NoteId(value=note_id_str))
    if note:
        return note

    raise ValueError(f"Note not found with ID: '{note_id_str}'")


def _resolve_by_slug(clean_slug: str, identifier: str, repository: NoteRepository) -> Note:
    slug = Slug(value=clean_slug.split(".")[-1] if "." in clean_slug else clean_slug)
    matches = repository.find_by_slug(slug=slug)

    if len(matches) == 1:
        return matches[0]

    if len(matches) > 1:
        candidates = ", ".join(f"'{n.metadata.id.value}' ({n.relative_path})" for n in matches)
        raise ValueError(f"Ambiguous identifier '{identifier}': matched {len(matches)} notes [{candidates}]. Please specify the explicit 14-digit NoteId.")

    raise ValueError(f"Note not found with identifier: '{identifier}'")
