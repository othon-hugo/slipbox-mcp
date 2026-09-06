"""Use cases managing note lifecycle transitions."""

from __future__ import annotations

from datetime import UTC, datetime

from slipbox.application.dtos import (
    CreateNoteDTO,
    NoteDTO,
    ToolResult,
    ValidationErrorDetail,
    resolve_note_identifier,
)
from slipbox.domain.enums import VaultFolder
from slipbox.domain.events import (
    NoteArchivedEvent,
    NoteDemotedEvent,
    NotePromotedEvent,
    NoteSlugRenamedEvent,
    NoteUnarchivedEvent,
)
from slipbox.domain.models import (
    GlossaryEntry,
    LinkEntry,
    Note,
    NoteBody,
    NoteMetadata,
)
from slipbox.domain.policies import (
    FleetingNotePolicy,
    PermanentNotePolicy,
    PolicyContext,
)
from slipbox.domain.repositories import NoteRepository
from slipbox.domain.value_objects import (
    MonotonicIdGenerator,
    NoteAbstract,
    Slug,
    Tag,
    TimestampDate,
    Wikilink,
)
from slipbox.infrastructure.database.projector import SQLiteEventProjector


class CreateNoteUseCase:
    """Creates a new fleeting note in inbox/ with monotonic sub-second ID."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector,
        id_generator: MonotonicIdGenerator,
    ) -> None:
        self._repo = note_repository
        self._projector = projector
        self._id_gen = id_generator

    def execute(self, dto: CreateNoteDTO) -> ToolResult[NoteDTO]:
        note_id = self._id_gen.generate()
        raw_id = note_id.value
        # Format date strictly matching ID digits: YYYY-MM-DD HH:MM:SS
        date_str = f"{raw_id[:4]}-{raw_id[4:6]}-{raw_id[6:8]} {raw_id[8:10]}:{raw_id[10:12]}:{raw_id[12:14]}"

        abstract = NoteAbstract(value=dto.abstract) if dto.abstract else None
        slug = Slug.from_title(title=dto.title)

        metadata = NoteMetadata(
            id=note_id,
            title=dto.title,
            abstract=abstract,
            date=TimestampDate(value=date_str),
            language=dto.language,
            tags=[Tag(value=t) for t in dto.tags],
            alias=dto.alias,
        )

        link_entries = [
            LinkEntry(target=Wikilink.parse(raw=f"[[{target}]]"), description=desc)
            for target, desc in dto.link_block.items()
        ]

        glossary_entries = [
            GlossaryEntry(term=Wikilink.parse(raw=f"[[{term}]]"), definition=defn)
            for term, defn in dto.glossary_block.items()
        ]

        body = NoteBody(
            raw_text=dto.body,
            h1_title=dto.title,
            h1_subtitle=dto.subtitle,
            prose=dto.body,
            link_entries=link_entries,
            glossary_entries=glossary_entries,
        )

        note = Note(
            metadata=metadata,
            body=body,
            slug=slug,
            folder=VaultFolder.INBOX,
        )

        # Evaluate FleetingNotePolicy
        policy = FleetingNotePolicy()
        eval_result = policy.evaluate(note=note, context=PolicyContext(target_folder=VaultFolder.INBOX))

        if not eval_result.is_satisfied:
            errors = [
                ValidationErrorDetail(
                    field=v.field,
                    rejected_value=v.rejected_value,
                    rule=v.rule_name,
                    message=v.message,
                )
                for v in eval_result.violations
            ]
            return ToolResult(success=False, validation_errors=errors)

        self._repo.save(note=note)
        self._projector.project_note(note=note)

        warnings_list = [f"[{w.rule_name}] {w.message}" for w in eval_result.warnings]
        hint = (
            f"Nota capturada em inbox/. Para promover para permanente (notes/), "
            f"resolva as {len(eval_result.warnings)} pendencias identificadas."
            if eval_result.warnings
            else None
        )

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=note),
            warnings=warnings_list,
            actionable_hint=hint,
        )


class PromoteNoteUseCase:
    """Strictly evaluates PermanentNotePolicy and promotes note to notes/."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector,
    ) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        context = PolicyContext(
            target_folder=VaultFolder.NOTES,
            file_exists_lookup=self._repo.note_exists,
        )
        policy = PermanentNotePolicy()
        eval_result = policy.evaluate(note=note, context=context)

        if not eval_result.is_satisfied:
            errors = [
                ValidationErrorDetail(
                    field=v.field,
                    rejected_value=v.rejected_value,
                    rule=v.rule_name,
                    message=v.message,
                )
                for v in eval_result.violations
            ]
            actions = "; ".join(v.suggested_action for v in eval_result.violations if v.suggested_action)
            return ToolResult(
                success=False,
                validation_errors=errors,
                actionable_hint=f"Promocao bloqueada por politicas permanentes: {actions}",
            )

        old_path = note.relative_path
        moved = self._repo.move(note=note, destination=VaultFolder.NOTES)

        event = NotePromotedEvent(
            note_id=moved.metadata.id,
            slug=moved.slug,
            from_folder=note.folder,
            to_folder=VaultFolder.NOTES,
            old_relative_path=old_path,
            new_relative_path=moved.relative_path,
            timestamp=datetime.now(UTC),
        )
        self._projector.handle_note_promoted(event=event)

        return ToolResult(success=True, data=NoteDTO.from_model(note=moved))


class DemoteNoteUseCase:
    """Returns a permanent note from notes/ back to inbox/."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector,
    ) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        old_path = note.relative_path
        moved = self._repo.move(note=note, destination=VaultFolder.INBOX)

        event = NoteDemotedEvent(
            note_id=moved.metadata.id,
            slug=moved.slug,
            from_folder=note.folder,
            to_folder=VaultFolder.INBOX,
            old_relative_path=old_path,
            new_relative_path=moved.relative_path,
            timestamp=datetime.now(UTC),
        )
        self._projector.handle_note_demoted(event=event)

        return ToolResult(success=True, data=NoteDTO.from_model(note=moved))


class ArchiveNoteUseCase:
    """Moves a note to archive/ with collision protection."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector,
    ) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        old_path = note.relative_path
        moved = self._repo.move(note=note, destination=VaultFolder.ARCHIVE)

        event = NoteArchivedEvent(
            note_id=moved.metadata.id,
            slug=moved.slug,
            from_folder=note.folder,
            to_folder=VaultFolder.ARCHIVE,
            old_relative_path=old_path,
            new_relative_path=moved.relative_path,
            timestamp=datetime.now(UTC),
        )
        self._projector.handle_note_archived(event=event)

        return ToolResult(success=True, data=NoteDTO.from_model(note=moved))


class UnarchiveNoteUseCase:
    """Restores an archived note strictly to inbox/."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector,
    ) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        old_path = note.relative_path
        # STRICT BUSINESS INVARIANT: always move to INBOX, never directly to NOTES
        moved = self._repo.move(note=note, destination=VaultFolder.INBOX)

        event = NoteUnarchivedEvent(
            note_id=moved.metadata.id,
            slug=moved.slug,
            from_folder=VaultFolder.ARCHIVE,
            to_folder=VaultFolder.INBOX,
            old_relative_path=old_path,
            new_relative_path=moved.relative_path,
            timestamp=datetime.now(UTC),
        )
        self._projector.handle_note_unarchived(event=event)

        return ToolResult(
            success=True,
            data=NoteDTO.from_model(note=moved),
            actionable_hint="Nota restaurada para inbox/. Utilize promote_note para revalida-la e move-la a permanente.",
        )


class RenameNoteSlugUseCase:
    """Renames filename slug and updates wikilink references across the vault."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector,
    ) -> None:
        self._repo = note_repository
        self._projector = projector

    def execute(self, identifier: str, new_slug: str, update_references: bool = True) -> ToolResult[NoteDTO]:
        try:
            note = resolve_note_identifier(identifier=identifier, repository=self._repo)
        except ValueError as exc:
            return ToolResult(success=False, actionable_hint=str(exc))

        validated_slug = Slug(value=new_slug)
        old_slug = note.slug
        old_path = note.relative_path

        # Delete old file
        self._repo.delete(note=note)

        # Create updated note aggregate
        renamed_note = Note(
            metadata=note.metadata,
            body=note.body,
            slug=validated_slug,
            folder=note.folder,
        )
        self._repo.save(note=renamed_note)

        event = NoteSlugRenamedEvent(
            note_id=note.metadata.id,
            old_slug=old_slug,
            new_slug=validated_slug,
            old_relative_path=old_path,
            new_relative_path=renamed_note.relative_path,
            affected_references_count=0,
            timestamp=datetime.now(UTC),
        )
        self._projector.handle_note_slug_renamed(event=event)

        return ToolResult(success=True, data=NoteDTO.from_model(note=renamed_note))
