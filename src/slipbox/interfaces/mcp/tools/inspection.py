"""MCP tool handlers for note and canvas inspection."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.queries.inspection import (
    InspectNoteUseCase,
    ReadCanvasUseCase,
    ReadNoteUseCase,
)

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from slipbox.domain.repositories import CanvasRepository, NoteRepository


def register_inspection_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    canvas_repository: CanvasRepository,
) -> None:
    """Registers inspection tools with the MCP server instance."""

    read_note_uc = ReadNoteUseCase(note_repository=note_repository)
    inspect_note_uc = InspectNoteUseCase(note_repository=note_repository)
    read_canvas_uc = ReadCanvasUseCase(canvas_repository=canvas_repository)

    @server.tool()
    def read_note(identifier: str) -> dict[str, Any]:
        """Returns the full parsed contents and structured representation of a note."""
        result = read_note_uc.execute(identifier=identifier)
        return result.model_dump()

    @server.tool()
    def inspect_note(identifier: str, fields: list[str] | None = None) -> dict[str, Any]:
        """Granular structural inspection of note sections (e.g. headings, frontmatter, abstract, body, links, glossary)."""
        result = inspect_note_uc.execute(identifier=identifier, fields=fields)
        return result.model_dump()

    @server.tool()
    def read_canvas(name: str) -> dict[str, Any]:
        """Reads an Obsidian JSON Canvas map by slug or filename."""
        result = read_canvas_uc.execute(name=name)
        return result.model_dump()
