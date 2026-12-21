"""Modular MCP tool registration handlers and compact response helpers."""

from __future__ import annotations

from typing import Any

from slipbox.application.dtos import NoteDTO, NoteMutationSummaryDTO, ToolResult


def compact_note_result(
    result: ToolResult[NoteDTO],
    changed: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Converts a NoteDTO ToolResult into a compact MCP response without full prose body."""
    if not result.success or result.data is None:
        return result.to_mcp_dict()

    compact: ToolResult[NoteMutationSummaryDTO] = ToolResult(
        success=True,
        data=NoteMutationSummaryDTO.from_note_dto(dto=result.data, changed=changed),
        warnings=result.warnings,
        actionable_hint=result.actionable_hint,
    )
    return compact.to_mcp_dict()
