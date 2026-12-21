"""Audit queries for checking note compliance against domain policies."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.dtos import ToolResult, resolve_note_identifier
from slipbox.domain.enums import FolderScope, VaultFolder
from slipbox.domain.policies import (
    RECOMMENDED_PROSE_LENGTH_DEFAULT,
    NoInlineLinksInBodyRule,
    PermanentNotePolicy,
    PolicyContext,
)
from slipbox.domain.value_objects import NoteId

if TYPE_CHECKING:
    from slipbox.domain.models import Note, NoteMetadata
    from slipbox.domain.repositories import NoteRepository
    from slipbox.infrastructure.database.query_service import SQLiteQueryService


class AuditNoteUseCase:
    """Use case for auditing a single note against domain policies."""

    def __init__(
        self,
        note_repository: NoteRepository,
        policy: PermanentNotePolicy | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._policy = policy or PermanentNotePolicy()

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

        context = PolicyContext(
            target_folder=note.folder,
            file_exists_lookup=lambda target: self._note_repository.find_by_id(note_id=NoteId(value=target)) is not None if target.isdigit() else True,
        )

        eval_result = self._policy.evaluate(note=note, context=context)

        violations_data = [
            {
                "rule": v.rule_name,
                "field": v.field,
                "message": v.message,
                "severity": v.severity.value,
                "suggested_action": v.suggested_action,
            }
            for v in eval_result.violations
        ]
        warnings_data = [
            {
                "rule": w.rule_name,
                "field": w.field,
                "message": w.message,
                "severity": w.severity.value,
                "suggested_action": w.suggested_action,
            }
            for w in eval_result.warnings
        ]

        return ToolResult(
            success=True,
            data={
                "id": note.metadata.id.value,
                "slug": note.slug.value,
                "folder": note.folder.value,
                "is_satisfied": eval_result.is_satisfied,
                "violations_count": len(eval_result.violations),
                "warnings_count": len(eval_result.warnings),
                "violations": violations_data,
                "warnings": warnings_data,
            },
        )


class AuditFrontmatterUseCase:
    """Use case for auditing frontmatter fields across one or more notes."""

    def __init__(self, note_repository: NoteRepository) -> None:
        self._note_repository = note_repository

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

        issues = self._collect_frontmatter_issues(metadata=note.metadata)

        return ToolResult(
            success=True,
            data={
                "id": note.metadata.id.value,
                "slug": note.slug.value,
                "issues_count": len(issues),
                "issues": issues,
            },
        )

    def _collect_frontmatter_issues(self, metadata: NoteMetadata) -> list[dict[str, str]]:
        issues: list[dict[str, str]] = []

        if not metadata.title.strip():
            issues.append({"field": "title", "issue": "Title cannot be empty."})

        if metadata.abstract is None:
            issues.append({"field": "abstract", "issue": "Abstract is missing."})
        elif not (100 <= len(metadata.abstract.value) <= 300):
            issues.append(
                {
                    "field": "abstract",
                    "issue": f"Abstract length {len(metadata.abstract.value)} is outside 100-300 range.",
                }
            )

        if not metadata.tags:
            issues.append({"field": "tags", "issue": "At least one tag is recommended."})

        return issues


class AuditBackmatterUseCase:
    """Use case for auditing links, glossary blocks, and prose inline-link leakage."""

    def __init__(self, note_repository: NoteRepository) -> None:
        self._note_repository = note_repository
        self._inline_links_rule = NoInlineLinksInBodyRule()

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

        issues = self._collect_backmatter_issues(note=note)
        inline_violations = self._inline_links_rule.evaluate(
            note=note,
            context=PolicyContext(target_folder=note.folder),
        )
        for violation in inline_violations:
            issues.append(
                {
                    "section": "body",
                    "rule": violation.rule_name,
                    "issue": violation.message,
                    "suggested_action": violation.suggested_action,
                }
            )

        return ToolResult(
            success=True,
            data={
                "id": note.metadata.id.value,
                "slug": note.slug.value,
                "links_count": len(note.body.link_entries),
                "glossary_count": len(note.body.glossary_entries),
                "inline_links_in_body_count": len(inline_violations),
                "issues": issues,
            },
        )

    def _collect_backmatter_issues(self, note: Note) -> list[dict[str, str]]:
        issues: list[dict[str, str]] = []
        if len(note.body.link_entries) < 5:
            issues.append(
                {
                    "section": "links",
                    "issue": f"Permanent note requires at least 5 links, found {len(note.body.link_entries)}.",
                }
            )

        if len(note.body.glossary_entries) < 5:
            issues.append(
                {
                    "section": "glossary",
                    "issue": f"Permanent note requires at least 5 glossary terms, found {len(note.body.glossary_entries)}.",
                }
            )

        return issues


class AuditFileReferencesUseCase:
    """Use case for identifying broken or unresolved file references in vault."""

    def __init__(self, query_service: SQLiteQueryService) -> None:
        self._query_service = query_service

    def execute(self, folder: str = "all") -> ToolResult:
        try:
            scope = FolderScope(folder.lower())
        except ValueError:
            scope = FolderScope.ALL

        broken = self._query_service.get_broken_file_references(folder=scope)
        return ToolResult(
            success=True,
            data={
                "folder": scope.value,
                "broken_references_count": len(broken),
                "broken_references": broken,
            },
        )


class AuditNotesBatchUseCase:
    """Audits multiple notes (by identifiers or folder) in one compact batch call."""

    def __init__(
        self,
        note_repository: NoteRepository,
        policy: PermanentNotePolicy | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._policy = policy or PermanentNotePolicy()

    def execute(
        self,
        identifiers: list[str] | None = None,
        folder: str = "inbox",
        min_chars: int = RECOMMENDED_PROSE_LENGTH_DEFAULT,
    ) -> ToolResult:
        notes, missing = self._load_target_notes(identifiers=identifiers, folder=folder)
        items = [self._evaluate_compact(note=note, min_chars=min_chars) for note in notes]
        passed_count = sum(1 for item in items if item["ok"])

        return ToolResult(
            success=True,
            data={
                "total": len(items),
                "passed_count": passed_count,
                "failed_count": len(items) - passed_count,
                "missing": missing,
                "notes": items,
            },
        )

    def _load_target_notes(self, identifiers: list[str] | None, folder: str) -> tuple[list[Note], list[str]]:
        if identifiers:
            return self._resolve_identifier_list(identifiers=identifiers)

        folder_enum = self._parse_vault_folder(folder=folder)
        return self._note_repository.list_all(folder=folder_enum), []

    def _resolve_identifier_list(self, identifiers: list[str]) -> tuple[list[Note], list[str]]:
        notes: list[Note] = []
        missing: list[str] = []
        for ident in identifiers:
            try:
                notes.append(resolve_note_identifier(identifier=ident, repository=self._note_repository))
            except ValueError:
                missing.append(ident)
        return notes, missing

    def _parse_vault_folder(self, folder: str) -> VaultFolder | None:
        normalized = folder.lower().strip()
        if normalized == "all":
            return None
        try:
            return VaultFolder(normalized)
        except ValueError:
            return VaultFolder.INBOX

    def _evaluate_compact(self, note: Note, min_chars: int) -> dict[str, Any]:
        context = PolicyContext(
            target_folder=note.folder,
            file_exists_lookup=self._note_repository.note_exists,
        )
        eval_result = self._policy.evaluate(note=note, context=context)
        prose_chars = len(note.body.prose.strip())
        return {
            "id": note.metadata.id.value,
            "slug": note.slug.value,
            "folder": note.folder.value,
            "chars": prose_chars,
            "below_depth_floor": prose_chars < min_chars,
            "links_count": len(note.body.link_entries),
            "glossary_count": len(note.body.glossary_entries),
            "ok": eval_result.is_satisfied,
            "errors": sorted({v.rule_name for v in eval_result.violations}),
            "warnings": sorted({w.rule_name for w in eval_result.warnings}),
        }
