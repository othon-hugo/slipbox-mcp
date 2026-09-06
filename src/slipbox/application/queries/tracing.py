"""Use case for tracing network connections and graph relationships of a note."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.dtos import ToolResult, resolve_note_identifier

if TYPE_CHECKING:
    from slipbox.domain.repositories import NoteRepository
    from slipbox.infrastructure.database.query_service import SQLiteQueryService


class TraceConnectionsUseCase:
    """Use case for tracing incoming, outgoing, and canvas references of a note."""

    def __init__(
        self,
        note_repository: NoteRepository,
        query_service: SQLiteQueryService | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._query_service = query_service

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

        note_id = note.metadata.id.value
        slug = note.slug.value

        outgoing: list[dict[str, Any]] = []
        for entry in note.body.link_entries:
            target_id_obj = entry.target.extract_note_id()
            outgoing.append(
                {
                    "target": entry.target.raw,
                    "clean_target": entry.target.target,
                    "is_file": entry.target.is_file_reference,
                    "target_id": target_id_obj.value if target_id_obj is not None else None,
                    "description": entry.description,
                }
            )

        incoming: list[dict[str, Any]] = []
        canvas_refs: list[dict[str, Any]] = []

        if self._query_service is not None:
            # Query incoming links via SQLite query service
            incoming = self._query_service.get_incoming_connections(
                target_identifier=note_id,
            )
            # Query canvas nodes referencing this note
            with self._query_service._conn_mgr.get_connection() as conn:
                canvas_rows = conn.execute(
                    """
                    SELECT canvas_slug, id, type, file, text
                    FROM canvas_nodes
                    WHERE file = ? OR file = ? OR file = ? OR file LIKE ?;
                    """,
                    (
                        note.relative_path,
                        note.filename,
                        f"{note_id}.{slug}",
                        f"%{note_id}%",
                    ),
                ).fetchall()
                canvas_refs = [dict(r) for r in canvas_rows]

        return ToolResult(
            success=True,
            data={
                "id": note_id,
                "slug": slug,
                "title": note.metadata.title,
                "folder": note.folder.value,
                "relative_path": note.relative_path,
                "outgoing_count": len(outgoing),
                "outgoing_links": outgoing,
                "incoming_count": len(incoming),
                "incoming_links": incoming,
                "canvas_references_count": len(canvas_refs),
                "canvas_references": canvas_refs,
            },
        )
