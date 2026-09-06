"""MCP tool handlers for block-level connections and glossary terms."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.commands.blocks import (
    AddGlossaryTermUseCase,
    AddNoteLinkUseCase,
    RemoveGlossaryTermUseCase,
    RemoveNoteLinkUseCase,
)

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from slipbox.domain.repositories import NoteRepository
    from slipbox.infrastructure.database.projector import SQLiteEventProjector


def register_block_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
) -> None:
    """Registers link and glossary block tools with the MCP server instance."""

    add_link_uc = AddNoteLinkUseCase(
        note_repository=note_repository,
        projector=projector,
    )
    remove_link_uc = RemoveNoteLinkUseCase(
        note_repository=note_repository,
        projector=projector,
    )
    add_term_uc = AddGlossaryTermUseCase(
        note_repository=note_repository,
        projector=projector,
    )
    remove_term_uc = RemoveGlossaryTermUseCase(
        note_repository=note_repository,
        projector=projector,
    )

    @server.tool()
    def add_note_link(
        identifier: str,
        target: str,
        description: str = "",
        bidirectional: bool = False,
    ) -> dict[str, Any]:
        """Adds a structured wikilink connection to a note's Links section."""
        result = add_link_uc.execute(
            identifier=identifier,
            target=target,
            description=description,
            bidirectional=bidirectional,
        )
        return result.model_dump()

    @server.tool()
    def remove_note_link(
        identifier: str,
        target: str,
        bidirectional: bool = False,
    ) -> dict[str, Any]:
        """Removes a wikilink connection from a note's Links section."""
        result = remove_link_uc.execute(
            identifier=identifier,
            target=target,
            bidirectional=bidirectional,
        )
        return result.model_dump()

    @server.tool()
    def add_glossary_term(
        identifier: str,
        term: str,
        definition: str,
    ) -> dict[str, Any]:
        """Adds a conceptual term and definition to a note's Glossary section."""
        result = add_term_uc.execute(
            identifier=identifier,
            term=term,
            definition=definition,
        )
        return result.model_dump()

    @server.tool()
    def remove_glossary_term(
        identifier: str,
        term: str,
    ) -> dict[str, Any]:
        """Removes a conceptual term from a note's Glossary section."""
        result = remove_term_uc.execute(
            identifier=identifier,
            term=term,
        )
        return result.model_dump()
