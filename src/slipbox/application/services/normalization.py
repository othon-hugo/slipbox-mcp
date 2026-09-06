"""Normalization service for note formatting and whitespace cleanup."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from slipbox.application.dtos import ToolResult, resolve_note_identifier
from slipbox.domain.models import Note, NoteBody, NoteMetadata
from slipbox.domain.value_objects import NoteAbstract

if TYPE_CHECKING:
    from slipbox.domain.repositories import NoteRepository
    from slipbox.infrastructure.database.projector import SQLiteEventProjector


class NormalizationService:
    """Standardizes whitespace, frontmatter fields, and prose formatting."""

    def normalize_note(self, note: Note) -> Note:
        """Applies comprehensive normalization to a Note aggregate."""
        normalized_metadata = self.normalize_frontmatter(metadata=note.metadata)
        normalized_body = self.normalize_body(body=note.body)

        return Note(
            metadata=normalized_metadata,
            body=normalized_body,
            slug=note.slug,
            folder=note.folder,
        )

    def normalize_frontmatter(self, metadata: NoteMetadata) -> NoteMetadata:
        """Trims whitespace and deduplicates aliases and tags."""
        clean_title = metadata.title.strip()
        clean_abstract = NoteAbstract(value=metadata.abstract.value.strip()) if metadata.abstract is not None else None

        seen_aliases: set[str] = set()
        clean_aliases: list[str] = []
        for a in metadata.alias:
            stripped = a.strip()
            if stripped and stripped not in seen_aliases:
                seen_aliases.add(stripped)
                clean_aliases.append(stripped)

        seen_tags: set[str] = set()
        clean_tags = []
        for t in metadata.tags:
            if t.value not in seen_tags:
                seen_tags.add(t.value)
                clean_tags.append(t)

        return NoteMetadata(
            id=metadata.id,
            title=clean_title,
            abstract=clean_abstract,
            date=metadata.date,
            language=metadata.language,
            tags=clean_tags,
            alias=clean_aliases,
        )

    def normalize_body(self, body: NoteBody) -> NoteBody:
        """Standardizes body prose whitespace, collapsing excessive linebreaks."""
        clean_h1_title = body.h1_title.strip() if body.h1_title else ""
        clean_h1_subtitle = body.h1_subtitle.strip() if body.h1_subtitle else None

        # Clean prose lines: strip trailing whitespace on each line
        lines = [line.rstrip() for line in body.prose.splitlines()]
        cleaned_prose = "\n".join(lines).strip()
        # Collapse 3 or more consecutive newlines into exactly 2
        cleaned_prose = re.sub(r"\n{3,}", "\n\n", cleaned_prose)

        raw_lines = [line.rstrip() for line in body.raw_text.splitlines()]
        cleaned_raw = "\n".join(raw_lines).strip()
        cleaned_raw = re.sub(r"\n{3,}", "\n\n", cleaned_raw)

        return NoteBody(
            raw_text=cleaned_raw,
            h1_title=clean_h1_title,
            h1_subtitle=clean_h1_subtitle,
            prose=cleaned_prose,
            link_entries=list(body.link_entries),
            glossary_entries=list(body.glossary_entries),
        )


class NormalizeNoteUseCase:
    """Use case for executing normalization on a stored note."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector | None = None,
        normalization_service: NormalizationService | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._projector = projector
        self._service = normalization_service or NormalizationService()

    def execute(self, identifier: str) -> ToolResult:
        try:
            note = resolve_note_identifier(
                identifier=identifier,
                repository=self._note_repository,
            )
        except ValueError as exc:
            return ToolResult(
                success=False,
                actionable_hint=str(exc),
            )

        normalized = self._service.normalize_note(note=note)
        self._note_repository.save(note=normalized)
        if self._projector is not None:
            self._projector.project_note(note=normalized)

        return ToolResult(
            success=True,
            data={
                "id": normalized.metadata.id.value,
                "slug": normalized.slug.value,
                "title": normalized.metadata.title,
                "folder": normalized.folder.value,
            },
        )
