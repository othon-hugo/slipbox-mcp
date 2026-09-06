"""Block-level update commands for note links and glossary entries."""

from __future__ import annotations

from typing import TYPE_CHECKING

from slipbox.application.dtos import NoteDTO, ToolResult, resolve_note_identifier
from slipbox.domain.models import GlossaryEntry, LinkEntry, Note, NoteBody
from slipbox.domain.value_objects import Wikilink

if TYPE_CHECKING:
    from slipbox.domain.repositories import NoteRepository
    from slipbox.infrastructure.database.projector import SQLiteEventProjector


class AddNoteLinkUseCase:
    """Use case for appending a wikilink to a note's Links section."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._projector = projector

    def execute(
        self,
        target: str,
        identifier: str | None = None,
        source_id: str | None = None,
        description: str = "",
        bidirectional: bool = False,
    ) -> ToolResult[NoteDTO]:
        lookup_id = identifier or source_id
        if not lookup_id:
            return ToolResult(
                success=False,
                actionable_hint="Either identifier or source_id must be provided.",
            )

        try:
            note = resolve_note_identifier(
                identifier=lookup_id,
                repository=self._note_repository,
            )
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        # Support target with or without brackets
        clean_target = target.strip()
        wikilink_str = clean_target if clean_target.startswith("[[") else f"[[{clean_target}]]"
        try:
            parsed_link = Wikilink.parse(raw=wikilink_str)
        except ValueError as err:
            return ToolResult(
                success=False,
                actionable_hint=f"Invalid target wikilink format: {err}",
            )

        # Check for duplicate
        for existing in note.body.link_entries:
            if existing.target.target == parsed_link.target:
                return ToolResult(
                    success=False,
                    actionable_hint=f"Link target already exists: {parsed_link.target}",
                )

        new_entry = LinkEntry(target=parsed_link, description=description.strip())
        updated_links = [*note.body.link_entries, new_entry]

        new_body = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=updated_links,
            glossary_entries=note.body.glossary_entries,
        )
        updated_note = Note(
            metadata=note.metadata,
            body=new_body,
            slug=note.slug,
            folder=note.folder,
        )

        self._note_repository.save(note=updated_note)
        if self._projector is not None:
            self._projector.project_note(note=updated_note)

        # Handle bidirectional backlink creation if requested
        if bidirectional:
            try:
                target_note = resolve_note_identifier(
                    identifier=parsed_link.target,
                    repository=self._note_repository,
                )
                backlink_str = f"[[{note.metadata.id.value}.{note.slug.value}]]"
                backlink_parsed = Wikilink.parse(raw=backlink_str)
                if not any(e.target.target == backlink_parsed.target for e in target_note.body.link_entries):
                    target_updated_links = [
                        *target_note.body.link_entries,
                        LinkEntry(target=backlink_parsed, description=f"backlink from {note.metadata.title}"),
                    ]
                    target_body = NoteBody(
                        raw_text=target_note.body.raw_text,
                        h1_title=target_note.body.h1_title,
                        h1_subtitle=target_note.body.h1_subtitle,
                        prose=target_note.body.prose,
                        link_entries=target_updated_links,
                        glossary_entries=target_note.body.glossary_entries,
                    )
                    target_updated = Note(
                        metadata=target_note.metadata,
                        body=target_body,
                        slug=target_note.slug,
                        folder=target_note.folder,
                    )
                    self._note_repository.save(note=target_updated)
                    if self._projector is not None:
                        self._projector.project_note(note=target_updated)
            except ValueError:
                # Target note not yet in vault (placeholder link)
                pass

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=updated_note),
        )


class RemoveNoteLinkUseCase:
    """Use case for removing a wikilink from a note's Links section."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._projector = projector

    def execute(
        self,
        target: str,
        identifier: str | None = None,
        source_id: str | None = None,
        bidirectional: bool = False,
    ) -> ToolResult[NoteDTO]:
        lookup_id = identifier or source_id
        if not lookup_id:
            return ToolResult(
                success=False,
                actionable_hint="Either identifier or source_id must be provided.",
            )

        try:
            note = resolve_note_identifier(
                identifier=lookup_id,
                repository=self._note_repository,
            )
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        clean_target = target.strip().removeprefix("[[").removesuffix("]]")
        original_count = len(note.body.link_entries)

        updated_links = [
            entry
            for entry in note.body.link_entries
            if entry.target.target != clean_target and entry.target.raw != target
        ]

        if len(updated_links) == original_count:
            return ToolResult(
                success=False,
                actionable_hint=f"Link target not found in note: {target}",
            )

        new_body = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=updated_links,
            glossary_entries=note.body.glossary_entries,
        )
        updated_note = Note(
            metadata=note.metadata,
            body=new_body,
            slug=note.slug,
            folder=note.folder,
        )

        self._note_repository.save(note=updated_note)
        if self._projector is not None:
            self._projector.project_note(note=updated_note)

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=updated_note),
        )


class AddGlossaryTermUseCase:
    """Use case for adding a term and definition to a note's Glossary section."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._projector = projector

    def execute(
        self,
        term: str,
        definition: str,
        identifier: str | None = None,
        source_id: str | None = None,
    ) -> ToolResult[NoteDTO]:
        lookup_id = identifier or source_id
        if not lookup_id:
            return ToolResult(
                success=False,
                actionable_hint="Either identifier or source_id must be provided.",
            )

        try:
            note = resolve_note_identifier(
                identifier=lookup_id,
                repository=self._note_repository,
            )
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        clean_term = term.strip()
        wikilink_str = clean_term if clean_term.startswith("[[") else f"[[{clean_term}]]"
        try:
            parsed_term = Wikilink.parse(raw=wikilink_str)
        except ValueError as err:
            return ToolResult(
                success=False,
                actionable_hint=f"Invalid glossary term wikilink: {err}",
            )

        for existing in note.body.glossary_entries:
            if existing.term.target == parsed_term.target:
                return ToolResult(
                    success=False,
                    actionable_hint=f"Glossary term already exists: {parsed_term.target}",
                )

        new_entry = GlossaryEntry(term=parsed_term, definition=definition.strip())
        updated_glossary = [*note.body.glossary_entries, new_entry]

        new_body = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=note.body.link_entries,
            glossary_entries=updated_glossary,
        )
        updated_note = Note(
            metadata=note.metadata,
            body=new_body,
            slug=note.slug,
            folder=note.folder,
        )

        self._note_repository.save(note=updated_note)
        if self._projector is not None:
            self._projector.project_note(note=updated_note)

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=updated_note),
        )


class RemoveGlossaryTermUseCase:
    """Use case for removing a term from a note's Glossary section."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._projector = projector

    def execute(
        self,
        term: str,
        identifier: str | None = None,
        source_id: str | None = None,
    ) -> ToolResult[NoteDTO]:
        lookup_id = identifier or source_id
        if not lookup_id:
            return ToolResult(
                success=False,
                actionable_hint="Either identifier or source_id must be provided.",
            )

        try:
            note = resolve_note_identifier(
                identifier=lookup_id,
                repository=self._note_repository,
            )
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        clean_term = term.strip().removeprefix("[[").removesuffix("]]")
        original_count = len(note.body.glossary_entries)

        updated_glossary = [
            entry for entry in note.body.glossary_entries if entry.term.target != clean_term and entry.term.raw != term
        ]

        if len(updated_glossary) == original_count:
            return ToolResult(
                success=False,
                actionable_hint=f"Glossary term not found in note: {term}",
            )

        new_body = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=note.body.link_entries,
            glossary_entries=updated_glossary,
        )
        updated_note = Note(
            metadata=note.metadata,
            body=new_body,
            slug=note.slug,
            folder=note.folder,
        )

        self._note_repository.save(note=updated_note)
        if self._projector is not None:
            self._projector.project_note(note=updated_note)

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=updated_note),
        )
