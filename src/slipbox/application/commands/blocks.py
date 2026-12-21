"""Block-level update commands for note links and glossary entries."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.dtos import NoteDTO, NoteMutationSummaryDTO, ToolResult, resolve_note_identifier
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
        note, err = self._resolve_source_note(identifier=identifier, source_id=source_id)
        if note is None:
            return ToolResult(success=False, actionable_hint=err)

        parsed_link, link_err = self._parse_and_validate_link(target=target, note=note)
        if parsed_link is None:
            return ToolResult(success=False, actionable_hint=link_err)

        new_entry = LinkEntry(target=parsed_link, description=description.strip())
        updated_note = self._append_link_entry(note=note, entry=new_entry)

        self._save_and_project(note=updated_note)

        if bidirectional:
            self._create_bidirectional_backlink(source_note=note, target_link=parsed_link)

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=updated_note),
        )

    def _resolve_source_note(self, identifier: str | None, source_id: str | None) -> tuple[Note | None, str | None]:
        lookup_id = identifier or source_id
        if not lookup_id:
            return None, "Either identifier or source_id must be provided."
        try:
            return resolve_note_identifier(identifier=lookup_id, repository=self._note_repository), None
        except ValueError as exc:
            return None, str(exc)

    def _parse_and_validate_link(self, target: str, note: Note) -> tuple[Wikilink | None, str | None]:
        try:
            parsed_link = self._parse_target_link(target=target)
        except ValueError as err:
            return None, f"Invalid target wikilink format: {err}"

        if self._has_duplicate_link(entries=note.body.link_entries, target=parsed_link.target):
            return None, f"Link target already exists: {parsed_link.target}"

        return parsed_link, None

    def _save_and_project(self, note: Note) -> None:
        self._note_repository.save(note=note)
        if self._projector is not None:
            self._projector.project_note(note=note)

    def _parse_target_link(self, target: str) -> Wikilink:
        clean_target = target.strip()
        wikilink_str = clean_target if clean_target.startswith("[[") else f"[[{clean_target}]]"
        return Wikilink.parse(raw=wikilink_str)

    def _has_duplicate_link(self, entries: list[LinkEntry], target: str) -> bool:
        return any(existing.target.target == target for existing in entries)

    def _append_link_entry(self, note: Note, entry: LinkEntry) -> Note:
        updated_links = [*note.body.link_entries, entry]
        new_body = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=updated_links,
            glossary_entries=note.body.glossary_entries,
        )
        return Note(
            metadata=note.metadata,
            body=new_body,
            slug=note.slug,
            folder=note.folder,
        )

    def _create_bidirectional_backlink(self, source_note: Note, target_link: Wikilink) -> None:
        try:
            target_note = resolve_note_identifier(
                identifier=target_link.target,
                repository=self._note_repository,
            )
            backlink_str = f"[[{source_note.metadata.id.value}.{source_note.slug.value}]]"
            backlink_parsed = Wikilink.parse(raw=backlink_str)

            if not self._has_duplicate_link(entries=target_note.body.link_entries, target=backlink_parsed.target):
                backlink_entry = LinkEntry(
                    target=backlink_parsed,
                    description=f"backlink from {source_note.metadata.title}",
                )
                target_updated = self._append_link_entry(note=target_note, entry=backlink_entry)
                self._note_repository.save(note=target_updated)
                if self._projector is not None:
                    self._projector.project_note(note=target_updated)
        except ValueError:
            pass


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

        updated_links = [entry for entry in note.body.link_entries if entry.target.target != clean_target and entry.target.raw != target]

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
        note, err = self._resolve_target_note(identifier=identifier, source_id=source_id)
        if note is None:
            return ToolResult(success=False, actionable_hint=err)

        parsed_term, term_err = self._parse_and_validate_term(term=term, note=note)
        if parsed_term is None:
            return ToolResult(success=False, actionable_hint=term_err)

        new_entry = GlossaryEntry(term=parsed_term, definition=definition.strip())
        updated_note = self._append_glossary_entry(note=note, entry=new_entry)

        self._save_and_project(note=updated_note)

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=updated_note),
        )

    def _resolve_target_note(self, identifier: str | None, source_id: str | None) -> tuple[Note | None, str | None]:
        lookup_id = identifier or source_id
        if not lookup_id:
            return None, "Either identifier or source_id must be provided."
        try:
            return resolve_note_identifier(identifier=lookup_id, repository=self._note_repository), None
        except ValueError as exc:
            return None, str(exc)

    def _parse_and_validate_term(self, term: str, note: Note) -> tuple[Wikilink | None, str | None]:
        try:
            parsed_term = self._parse_glossary_term(term=term)
        except ValueError as err:
            return None, f"Invalid glossary term wikilink: {err}"

        if self._has_duplicate_term(entries=note.body.glossary_entries, target=parsed_term.target):
            return None, f"Glossary term already exists: {parsed_term.target}"

        return parsed_term, None

    def _save_and_project(self, note: Note) -> None:
        self._note_repository.save(note=note)
        if self._projector is not None:
            self._projector.project_note(note=note)

    def _parse_glossary_term(self, term: str) -> Wikilink:
        clean_term = term.strip()
        wikilink_str = clean_term if clean_term.startswith("[[") else f"[[{clean_term}]]"
        return Wikilink.parse(raw=wikilink_str)

    def _has_duplicate_term(self, entries: list[GlossaryEntry], target: str) -> bool:
        return any(existing.term.target == target for existing in entries)

    def _append_glossary_entry(self, note: Note, entry: GlossaryEntry) -> Note:
        updated_glossary = [*note.body.glossary_entries, entry]
        new_body = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=note.body.link_entries,
            glossary_entries=updated_glossary,
        )
        return Note(
            metadata=note.metadata,
            body=new_body,
            slug=note.slug,
            folder=note.folder,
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

        updated_glossary = [entry for entry in note.body.glossary_entries if entry.term.target != clean_term and entry.term.raw != term]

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


class AddNoteLinksBatchUseCase:
    """Appends multiple wikilinks to a note's Links section in a single atomic write."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._projector = projector
        self._single_uc = AddNoteLinkUseCase(note_repository=note_repository, projector=projector)

    def execute(
        self,
        identifier: str,
        links: dict[str, str],
        bidirectional: bool = False,
    ) -> ToolResult[NoteMutationSummaryDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._note_repository)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        updated_links, added, skipped = self._merge_links(existing=note.body.link_entries, links=links)
        updated_note = self._build_updated_note(note=note, updated_links=updated_links)
        self._save_and_project(note=updated_note)

        if bidirectional:
            self._apply_bidirectional_links(source_note=updated_note, added_links=added)

        changed: dict[str, Any] = {"added_count": len(added), "skipped_duplicates": skipped}
        return ToolResult(
            success=True,
            data=NoteMutationSummaryDTO.from_model(note=updated_note, changed=changed),
        )

    def _merge_links(
        self,
        existing: list[LinkEntry],
        links: dict[str, str],
    ) -> tuple[list[LinkEntry], list[Wikilink], list[str]]:
        merged = list(existing)
        seen = {entry.target.target.lower() for entry in existing}
        added: list[Wikilink] = []
        skipped: list[str] = []

        for raw_target, description in links.items():
            parsed = self._single_uc._parse_target_link(target=raw_target)
            key = parsed.target.lower()
            if key in seen:
                skipped.append(parsed.target)
                continue
            seen.add(key)
            merged.append(LinkEntry(target=parsed, description=description.strip()))
            added.append(parsed)

        return merged, added, skipped

    def _build_updated_note(self, note: Note, updated_links: list[LinkEntry]) -> Note:
        new_body = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=updated_links,
            glossary_entries=note.body.glossary_entries,
        )
        return Note(metadata=note.metadata, body=new_body, slug=note.slug, folder=note.folder)

    def _save_and_project(self, note: Note) -> None:
        self._note_repository.save(note=note)
        if self._projector is not None:
            self._projector.project_note(note=note)

    def _apply_bidirectional_links(self, source_note: Note, added_links: list[Wikilink]) -> None:
        for parsed_link in added_links:
            self._single_uc._create_bidirectional_backlink(source_note=source_note, target_link=parsed_link)


class AddGlossaryTermsBatchUseCase:
    """Appends multiple glossary terms to a note's Glossary section in a single atomic write."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._projector = projector
        self._single_uc = AddGlossaryTermUseCase(note_repository=note_repository, projector=projector)

    def execute(
        self,
        identifier: str,
        terms: dict[str, str],
    ) -> ToolResult[NoteMutationSummaryDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._note_repository)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        updated_glossary, added_count, skipped = self._merge_terms(existing=note.body.glossary_entries, terms=terms)
        updated_note = self._build_updated_note(note=note, updated_glossary=updated_glossary)
        self._save_and_project(note=updated_note)

        changed: dict[str, Any] = {"added_count": added_count, "skipped_duplicates": skipped}
        return ToolResult(
            success=True,
            data=NoteMutationSummaryDTO.from_model(note=updated_note, changed=changed),
        )

    def _merge_terms(
        self,
        existing: list[GlossaryEntry],
        terms: dict[str, str],
    ) -> tuple[list[GlossaryEntry], int, list[str]]:
        merged = list(existing)
        seen = {entry.term.target.lower() for entry in existing}
        added_count = 0
        skipped: list[str] = []

        for raw_term, definition in terms.items():
            parsed = self._single_uc._parse_glossary_term(term=raw_term)
            key = parsed.target.lower()
            if key in seen:
                skipped.append(parsed.target)
                continue
            seen.add(key)
            merged.append(GlossaryEntry(term=parsed, definition=definition.strip()))
            added_count += 1

        return merged, added_count, skipped

    def _build_updated_note(self, note: Note, updated_glossary: list[GlossaryEntry]) -> Note:
        new_body = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=note.body.link_entries,
            glossary_entries=updated_glossary,
        )
        return Note(metadata=note.metadata, body=new_body, slug=note.slug, folder=note.folder)

    def _save_and_project(self, note: Note) -> None:
        self._note_repository.save(note=note)
        if self._projector is not None:
            self._projector.project_note(note=note)
