"""Use cases for granular, surgical note content updates."""

from __future__ import annotations

import re

from slipbox.application.dtos import (
    NoteDTO,
    ToolResult,
    ValidationErrorDetail,
    resolve_note_identifier,
)
from slipbox.domain.enums import AliasUpdateMode, TagUpdateMode
from slipbox.domain.models import Note, NoteBody, NoteMetadata
from slipbox.domain.policies import NoInlineLinksInBodyRule, PolicyContext
from slipbox.domain.repositories import NoteRepository
from slipbox.domain.value_objects import NoteAbstract, Tag
from slipbox.infrastructure.database.projector import SQLiteEventProjector


def _collect_inline_link_warnings(note: Note) -> tuple[list[str], str | None]:
    """Evaluates prose for inline links and returns advisory warnings without blocking."""
    rule = NoInlineLinksInBodyRule(advisory_only=True)
    violations = rule.evaluate(note=note, context=PolicyContext(target_folder=note.folder))
    if not violations:
        return [], None

    warnings = [f"[{v.rule_name}] {v.message}" for v in violations]
    hint = "Links inline detectados no corpo da prosa. Remova-os mantendo apenas texto simples e registre as conexoes em %% link-block via add_note_link."
    return warnings, hint


class UpdateTitleUseCase:
    """Updates note title in frontmatter and H1 heading without touching filename."""

    def __init__(self, note_repository: NoteRepository, projector: SQLiteEventProjector) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str, new_title: str) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        clean_title = new_title.strip()
        new_metadata = NoteMetadata(
            id=note.metadata.id,
            title=clean_title,
            abstract=note.metadata.abstract,
            date=note.metadata.date,
            language=note.metadata.language,
            tags=note.metadata.tags,
            alias=note.metadata.alias,
        )
        new_body = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=clean_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=note.body.link_entries,
            glossary_entries=note.body.glossary_entries,
        )
        updated_note = Note(
            metadata=new_metadata,
            body=new_body,
            slug=note.slug,
            folder=note.folder,
        )

        self._repo.save(note=updated_note)
        self._projector.project_note(note=updated_note)

        return ToolResult(success=True, data=NoteDTO.from_model(note=updated_note))


class UpdateSubtitleUseCase:
    """Updates, adds, or clears the H1 subtitle."""

    def __init__(self, note_repository: NoteRepository, projector: SQLiteEventProjector) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str, new_subtitle: str | None) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        sub = new_subtitle.strip() if new_subtitle else None
        new_body = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=sub,
            prose=note.body.prose,
            link_entries=note.body.link_entries,
            glossary_entries=note.body.glossary_entries,
        )
        updated_note = Note(
            metadata=note.metadata,
            body=new_body,
            slug=note.slug,
            folder=note.folder,
        )
        self._repo.save(note=updated_note)
        self._projector.project_note(note=updated_note)

        return ToolResult(success=True, data=NoteDTO.from_model(note=updated_note))


class UpdateAbstractUseCase:
    """Updates the frontmatter abstract, enforcing length boundaries."""

    def __init__(self, note_repository: NoteRepository, projector: SQLiteEventProjector) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str, new_abstract: str) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        try:
            abstract_vo = NoteAbstract(value=new_abstract)
        except ValueError as exc:
            err = ValidationErrorDetail(
                field="abstract",
                rejected_value=f"{len(new_abstract.strip())} chars",
                rule="AbstractLengthRule",
                message=str(exc),
            )
            return ToolResult(success=False, validation_errors=[err])

        new_metadata = NoteMetadata(
            id=note.metadata.id,
            title=note.metadata.title,
            abstract=abstract_vo,
            date=note.metadata.date,
            language=note.metadata.language,
            tags=note.metadata.tags,
            alias=note.metadata.alias,
        )
        updated_note = Note(
            metadata=new_metadata,
            body=note.body,
            slug=note.slug,
            folder=note.folder,
        )
        self._repo.save(note=updated_note)
        self._projector.project_note(note=updated_note)

        return ToolResult(success=True, data=NoteDTO.from_model(note=updated_note))


class UpdateBodyUseCase:
    """Replaces the body prose completely, keeping frontmatter and delimited blocks intact."""

    def __init__(self, note_repository: NoteRepository, projector: SQLiteEventProjector) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str, new_body: str) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        new_body_model = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=new_body.strip(),
            link_entries=note.body.link_entries,
            glossary_entries=note.body.glossary_entries,
        )
        updated_note = Note(
            metadata=note.metadata,
            body=new_body_model,
            slug=note.slug,
            folder=note.folder,
        )
        self._repo.save(note=updated_note)
        self._projector.project_note(note=updated_note)
        warnings, hint = _collect_inline_link_warnings(note=updated_note)

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=updated_note),
            warnings=warnings,
            actionable_hint=hint,
        )


class AppendBodyUseCase:
    """Appends text paragraphs to the body prose."""

    def __init__(self, note_repository: NoteRepository, projector: SQLiteEventProjector) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str, text_to_append: str) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        combined_prose = f"{note.body.prose}\n\n{text_to_append.strip()}"
        new_body_model = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=combined_prose.strip(),
            link_entries=note.body.link_entries,
            glossary_entries=note.body.glossary_entries,
        )
        updated_note = Note(
            metadata=note.metadata,
            body=new_body_model,
            slug=note.slug,
            folder=note.folder,
        )
        self._repo.save(note=updated_note)
        self._projector.project_note(note=updated_note)
        warnings, hint = _collect_inline_link_warnings(note=updated_note)

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=updated_note),
            warnings=warnings,
            actionable_hint=hint,
        )


class PatchBodyPatternUseCase:
    """Surgical regex replacement applied strictly to body prose."""

    def __init__(self, note_repository: NoteRepository, projector: SQLiteEventProjector) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(
        self,
        identifier: str,
        pattern: str,
        replacement: str,
        count: int = 0,
    ) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        patched_prose = re.sub(pattern, replacement, note.body.prose, count=count)
        new_body_model = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=patched_prose,
            link_entries=note.body.link_entries,
            glossary_entries=note.body.glossary_entries,
        )
        updated_note = Note(
            metadata=note.metadata,
            body=new_body_model,
            slug=note.slug,
            folder=note.folder,
        )
        self._repo.save(note=updated_note)
        self._projector.project_note(note=updated_note)
        warnings, hint = _collect_inline_link_warnings(note=updated_note)

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=updated_note),
            warnings=warnings,
            actionable_hint=hint,
        )


class UpdateTagsUseCase:
    """Granular tag mutation supporting replace, add, and remove modes."""

    def __init__(self, note_repository: NoteRepository, projector: SQLiteEventProjector) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str, tags: list[str], mode: TagUpdateMode = TagUpdateMode.REPLACE) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        existing_tags = {t.value for t in note.metadata.tags}
        input_tags = {Tag(value=t).value for t in tags}

        if mode == TagUpdateMode.REPLACE:
            final_tags = input_tags
        elif mode == TagUpdateMode.ADD:
            final_tags = existing_tags | input_tags
        elif mode == TagUpdateMode.REMOVE:
            final_tags = existing_tags - input_tags
        else:
            final_tags = input_tags

        new_metadata = NoteMetadata(
            id=note.metadata.id,
            title=note.metadata.title,
            abstract=note.metadata.abstract,
            date=note.metadata.date,
            language=note.metadata.language,
            tags=[Tag(value=t) for t in sorted(final_tags)],
            alias=note.metadata.alias,
        )
        updated_note = Note(
            metadata=new_metadata,
            body=note.body,
            slug=note.slug,
            folder=note.folder,
        )
        self._repo.save(note=updated_note)
        self._projector.project_note(note=updated_note)

        return ToolResult(success=True, data=NoteDTO.from_model(note=updated_note))


class UpdateAliasesUseCase:
    """Granular alias mutation supporting replace, add, and remove modes."""

    def __init__(self, note_repository: NoteRepository, projector: SQLiteEventProjector) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str, aliases: list[str], mode: AliasUpdateMode = AliasUpdateMode.REPLACE) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        existing_aliases = set(note.metadata.alias)
        input_aliases = {a.strip() for a in aliases if a.strip()}

        if mode == AliasUpdateMode.REPLACE:
            final_aliases = input_aliases
        elif mode == AliasUpdateMode.ADD:
            final_aliases = existing_aliases | input_aliases
        elif mode == AliasUpdateMode.REMOVE:
            final_aliases = existing_aliases - input_aliases
        else:
            final_aliases = input_aliases

        new_metadata = NoteMetadata(
            id=note.metadata.id,
            title=note.metadata.title,
            abstract=note.metadata.abstract,
            date=note.metadata.date,
            language=note.metadata.language,
            tags=note.metadata.tags,
            alias=sorted(final_aliases),
        )
        updated_note = Note(
            metadata=new_metadata,
            body=note.body,
            slug=note.slug,
            folder=note.folder,
        )
        self._repo.save(note=updated_note)
        self._projector.project_note(note=updated_note)

        return ToolResult(success=True, data=NoteDTO.from_model(note=updated_note))


class ReplaceSectionUseCase:
    """Replaces only the content under a specific Markdown heading in body prose."""

    def __init__(self, note_repository: NoteRepository, projector: SQLiteEventProjector) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str, heading: str, new_content: str) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        lines = note.body.prose.splitlines()
        span = self._find_section_span(lines=lines, target_heading=heading.strip())
        if span is None:
            return ToolResult(
                success=False,
                actionable_hint=f"Secao '{heading}' nao encontrada no corpo da nota.",
            )

        start_idx, end_idx = span
        replacement_lines = [lines[start_idx], "", new_content.strip(), ""]
        updated_prose = "\n".join([*lines[:start_idx], *replacement_lines, *lines[end_idx:]]).strip()

        updated_note = self._build_note_with_prose(note=note, prose=updated_prose)
        self._repo.save(note=updated_note)
        self._projector.project_note(note=updated_note)
        warnings, hint = _collect_inline_link_warnings(note=updated_note)

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=updated_note),
            warnings=warnings,
            actionable_hint=hint,
        )

    def _find_section_span(self, lines: list[str], target_heading: str) -> tuple[int, int] | None:
        normalized_target = target_heading.lstrip("#").strip().lower()
        start_info = self._find_heading_start(lines=lines, normalized_target=normalized_target)
        if start_info is None:
            return None
        start_idx, target_level = start_info
        end_idx = self._find_heading_end(lines=lines, start_idx=start_idx + 1, target_level=target_level)
        return start_idx, end_idx

    def _find_heading_start(self, lines: list[str], normalized_target: str) -> tuple[int, int] | None:
        in_fence = False
        heading_re = re.compile(r"^(#{1,6})\s+(.+)$")
        for idx, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_fence = not in_fence
                continue
            if not in_fence and (match := heading_re.match(stripped)) is not None:
                if match.group(2).strip().lower() == normalized_target:
                    return idx, len(match.group(1))
        return None

    def _find_heading_end(self, lines: list[str], start_idx: int, target_level: int) -> int:
        in_fence = False
        heading_re = re.compile(r"^(#{1,6})\s+(.+)$")
        for idx in range(start_idx, len(lines)):
            stripped = lines[idx].strip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_fence = not in_fence
                continue
            if not in_fence and (match := heading_re.match(stripped)) is not None and len(match.group(1)) <= target_level:
                return idx
        return len(lines)

    def _build_note_with_prose(self, note: Note, prose: str) -> Note:
        new_body = NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=prose,
            link_entries=note.body.link_entries,
            glossary_entries=note.body.glossary_entries,
        )
        return Note(metadata=note.metadata, body=new_body, slug=note.slug, folder=note.folder)
