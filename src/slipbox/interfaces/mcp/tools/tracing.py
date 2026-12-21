"""MCP tool handlers for graph connection tracing."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.queries.tracing import TraceConnectionsUseCase

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from slipbox.domain.repositories import NoteRepository
    from slipbox.infrastructure.database.query_service import SQLiteQueryService


def register_tracing_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    query_service: SQLiteQueryService,
) -> None:
    """Registers graph connection tracing tools with the MCP server instance."""

    trace_uc = TraceConnectionsUseCase(
        note_repository=note_repository,
        query_service=query_service,
    )

    @server.tool()
    def trace_connections(identifier: str) -> dict[str, Any]:
        """Traces incoming backlinks, outgoing forward links, and canvas map references for a note."""
        result = trace_uc.execute(identifier=identifier)
        return result.to_mcp_dict()
