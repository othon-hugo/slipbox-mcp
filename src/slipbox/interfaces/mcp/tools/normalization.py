"""MCP tool handlers for note normalization and whitespace standardization."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.services.normalization import NormalizeNoteUseCase

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from slipbox.domain.repositories import NoteRepository
    from slipbox.infrastructure.database.projector import SQLiteEventProjector


def register_normalization_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
) -> None:
    """Registers normalization tools with the MCP server instance."""

    normalize_uc = NormalizeNoteUseCase(
        note_repository=note_repository,
        projector=projector,
    )

    @server.tool()
    def normalize_note(identifier: str) -> dict[str, Any]:
        """Standardizes frontmatter, deduplicates tags and aliases, and formats body whitespace."""
        result = normalize_uc.execute(identifier=identifier)
        return result.model_dump()
