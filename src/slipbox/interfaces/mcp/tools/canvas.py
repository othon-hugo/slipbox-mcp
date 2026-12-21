"""MCP tool handlers for Obsidian JSON Canvas operations."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.commands.canvas import CreateCanvasUseCase

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from slipbox.domain.repositories import CanvasRepository
    from slipbox.infrastructure.database.projector import SQLiteEventProjector


def register_canvas_tools(
    server: MCPServer,
    canvas_repository: CanvasRepository,
    projector: SQLiteEventProjector,
) -> None:
    """Registers canvas tools with the MCP server instance."""

    create_canvas_uc = CreateCanvasUseCase(
        canvas_repository=canvas_repository,
        projector=projector,
    )

    @server.tool()
    def create_canvas(
        title: str,
        slug: str | None = None,
        nodes: list[dict[str, Any]] | None = None,
        edges: list[dict[str, Any]] | None = None,
        tags: list[str] | None = None,
        language: str = "pt",
    ) -> dict[str, Any]:
        """Creates a new Obsidian JSON Canvas map in maps/ with nodes and edges."""
        result = create_canvas_uc.execute(
            title=title,
            slug=slug,
            nodes=nodes,
            edges=edges,
            tags=tags,
            language=language,
        )
        return result.to_mcp_dict()
