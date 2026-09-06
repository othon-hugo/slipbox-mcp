"""MCP tool handlers for granular note updates."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.commands.updates import (
    AppendBodyUseCase,
    PatchBodyPatternUseCase,
    UpdateAbstractUseCase,
    UpdateAliasesUseCase,
    UpdateBodyUseCase,
    UpdateSubtitleUseCase,
    UpdateTagsUseCase,
    UpdateTitleUseCase,
)
from slipbox.domain.enums import AliasUpdateMode, TagUpdateMode

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from slipbox.domain.repositories import NoteRepository
    from slipbox.infrastructure.database.projector import SQLiteEventProjector


def register_update_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
) -> None:
    """Registers granular update tools with the MCP server instance."""
    _register_header_update_tools(server=server, note_repository=note_repository, projector=projector)
    _register_body_update_tools(server=server, note_repository=note_repository, projector=projector)
    _register_taxonomy_update_tools(server=server, note_repository=note_repository, projector=projector)


def _register_header_update_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
) -> None:
    update_title_uc = UpdateTitleUseCase(note_repository=note_repository, projector=projector)
    update_sub_uc = UpdateSubtitleUseCase(note_repository=note_repository, projector=projector)
    update_abs_uc = UpdateAbstractUseCase(note_repository=note_repository, projector=projector)

    @server.tool()
    def update_title(identifier: str, new_title: str) -> dict[str, Any]:
        """Updates the title in frontmatter and H1 heading without renaming the file."""
        result = update_title_uc.execute(identifier=identifier, new_title=new_title)
        return result.model_dump()

    @server.tool()
    def update_subtitle(identifier: str, new_subtitle: str | None = None) -> dict[str, Any]:
        """Updates or clears the H1 subtitle of a note."""
        result = update_sub_uc.execute(identifier=identifier, new_subtitle=new_subtitle)
        return result.model_dump()

    @server.tool()
    def update_abstract(identifier: str, new_abstract: str) -> dict[str, Any]:
        """Updates the note abstract with strict 100-300 character boundary validation."""
        result = update_abs_uc.execute(identifier=identifier, new_abstract=new_abstract)
        return result.model_dump()


def _register_body_update_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
) -> None:
    update_body_uc = UpdateBodyUseCase(note_repository=note_repository, projector=projector)
    append_body_uc = AppendBodyUseCase(note_repository=note_repository, projector=projector)
    patch_body_uc = PatchBodyPatternUseCase(note_repository=note_repository, projector=projector)

    @server.tool()
    def update_body(identifier: str, new_body: str) -> dict[str, Any]:
        """Replaces the prose section of a note, preserving H1, links, and glossary."""
        result = update_body_uc.execute(identifier=identifier, new_body=new_body)
        return result.model_dump()

    @server.tool()
    def append_body(identifier: str, text_to_append: str) -> dict[str, Any]:
        """Appends text to the end of the note prose section before links and glossary."""
        result = append_body_uc.execute(identifier=identifier, text_to_append=text_to_append)
        return result.model_dump()

    @server.tool()
    def patch_body_pattern(identifier: str, pattern: str, replacement: str) -> dict[str, Any]:
        """Replaces text in the note prose matching a regex pattern or literal string."""
        result = patch_body_uc.execute(identifier=identifier, pattern=pattern, replacement=replacement)
        return result.model_dump()


def _register_taxonomy_update_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
) -> None:
    update_tags_uc = UpdateTagsUseCase(note_repository=note_repository, projector=projector)
    update_aliases_uc = UpdateAliasesUseCase(note_repository=note_repository, projector=projector)

    @server.tool()
    def update_tags(identifier: str, tags: list[str], mode: str = "add") -> dict[str, Any]:
        """Updates note tags using mode 'add', 'remove', or 'replace'."""
        try:
            mode_enum = TagUpdateMode(mode.lower().strip())
        except ValueError:
            mode_enum = TagUpdateMode.ADD
        result = update_tags_uc.execute(identifier=identifier, tags=tags, mode=mode_enum)
        return result.model_dump()

    @server.tool()
    def update_aliases(identifier: str, aliases: list[str], mode: str = "add") -> dict[str, Any]:
        """Updates note aliases using mode 'add', 'remove', or 'replace'."""
        try:
            mode_enum = AliasUpdateMode(mode.lower().strip())
        except ValueError:
            mode_enum = AliasUpdateMode.ADD
        result = update_aliases_uc.execute(identifier=identifier, aliases=aliases, mode=mode_enum)
        return result.model_dump()
