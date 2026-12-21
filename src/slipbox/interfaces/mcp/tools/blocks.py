"""MCP tool handlers for block-level connections and glossary terms."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.commands.blocks import (
    AddGlossaryTermsBatchUseCase,
    AddGlossaryTermUseCase,
    AddNoteLinksBatchUseCase,
    AddNoteLinkUseCase,
    RemoveGlossaryTermUseCase,
    RemoveNoteLinkUseCase,
)
from slipbox.interfaces.mcp.tools import compact_note_result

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
    _register_link_block_tools(server=server, note_repository=note_repository, projector=projector)
    _register_glossary_block_tools(server=server, note_repository=note_repository, projector=projector)


def _register_link_block_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
) -> None:
    add_link_uc = AddNoteLinkUseCase(note_repository=note_repository, projector=projector)
    add_links_batch_uc = AddNoteLinksBatchUseCase(note_repository=note_repository, projector=projector)
    remove_link_uc = RemoveNoteLinkUseCase(note_repository=note_repository, projector=projector)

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
        return compact_note_result(result=result, changed={"added_link": target})

    @server.tool()
    def add_note_links(
        identifier: str,
        links: dict[str, str],
        bidirectional: bool = False,
    ) -> dict[str, Any]:
        """Adds multiple structured wikilink connections to a note's Links section in one atomic write."""
        result = add_links_batch_uc.execute(
            identifier=identifier,
            links=links,
            bidirectional=bidirectional,
        )
        return result.to_mcp_dict()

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
        return compact_note_result(result=result, changed={"removed_link": target})


def _register_glossary_block_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
) -> None:
    add_term_uc = AddGlossaryTermUseCase(note_repository=note_repository, projector=projector)
    add_terms_batch_uc = AddGlossaryTermsBatchUseCase(note_repository=note_repository, projector=projector)
    remove_term_uc = RemoveGlossaryTermUseCase(note_repository=note_repository, projector=projector)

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
        return compact_note_result(result=result, changed={"added_term": term})

    @server.tool()
    def add_glossary_terms(
        identifier: str,
        terms: dict[str, str],
    ) -> dict[str, Any]:
        """Adds multiple conceptual terms and definitions to a note's Glossary section in one atomic write."""
        result = add_terms_batch_uc.execute(
            identifier=identifier,
            terms=terms,
        )
        return result.to_mcp_dict()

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
        return compact_note_result(result=result, changed={"removed_term": term})
