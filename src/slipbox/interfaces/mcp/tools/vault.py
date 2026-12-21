"""MCP tool handlers for vault-wide search, metrics, taxonomy, and synchronization."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.dtos import ToolResult
from slipbox.domain.enums import FolderScope

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from slipbox.domain.repositories import CanvasRepository, NoteRepository
    from slipbox.infrastructure.database.projector import SQLiteEventProjector
    from slipbox.infrastructure.database.query_service import SQLiteQueryService


def register_vault_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    canvas_repository: CanvasRepository,
    query_service: SQLiteQueryService,
    projector: SQLiteEventProjector,
) -> None:
    """Registers vault-level search, analytics, and sync tools with the MCP server instance."""
    _register_vault_query_tools(server=server, query_service=query_service)
    _register_vault_sync_tools(
        server=server,
        note_repository=note_repository,
        canvas_repository=canvas_repository,
        projector=projector,
    )


def _register_vault_query_tools(
    server: MCPServer,
    query_service: SQLiteQueryService,
) -> None:
    @server.tool()
    def search_notes(
        query: str = "",
        folder: str = "all",
        tags: list[str] | None = None,
        is_regex: bool = False,
        limit: int = 15,
        offset: int = 0,
        include_abstract: bool = False,
    ) -> dict[str, Any]:
        """Faceted search across notes using SQLite read model (compact by default; set include_abstract=True for full metadata)."""
        try:
            scope = FolderScope(folder.lower().strip())
        except ValueError:
            scope = FolderScope.ALL

        results = query_service.search_notes(
            query=query,
            folder=scope,
            tags=tags or [],
            is_regex=is_regex,
            limit=limit,
            offset=offset,
            include_abstract=include_abstract,
        )
        tool_result: ToolResult[list[dict[str, Any]]] = ToolResult(
            success=True,
            data=results,
        )
        return tool_result.to_mcp_dict()

    @server.tool()
    def inspect_vault_health() -> dict[str, Any]:
        """Returns aggregate health metrics of the vault including note counts, links, and orphans."""
        metrics = query_service.inspect_vault_health()
        tool_result: ToolResult[dict[str, Any]] = ToolResult(
            success=True,
            data=metrics,
        )
        return tool_result.to_mcp_dict()

    @server.tool()
    def inspect_vault_taxonomy() -> dict[str, Any]:
        """Returns all tags in the vault ordered by frequency of usage."""
        tags = query_service.inspect_vault_taxonomy()
        tool_result: ToolResult[list[dict[str, Any]]] = ToolResult(
            success=True,
            data=tags,
        )
        return tool_result.to_mcp_dict()


def _register_vault_sync_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    canvas_repository: CanvasRepository,
    projector: SQLiteEventProjector,
) -> None:
    @server.tool()
    def sync_read_model() -> dict[str, Any]:
        """Re-scans filesystem notes and canvases and rebuilds the SQLite read model database."""
        notes = note_repository.list_all()
        canvases = canvas_repository.list_all()
        projector.rebuild_vault(notes=notes, canvases=canvases)
        tool_result: ToolResult[dict[str, int]] = ToolResult(
            success=True,
            data={
                "indexed_notes": len(notes),
                "indexed_canvases": len(canvases),
            },
        )
        return tool_result.to_mcp_dict()
