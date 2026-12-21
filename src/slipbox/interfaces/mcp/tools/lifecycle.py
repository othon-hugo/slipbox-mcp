"""MCP tool handlers for note lifecycle operations."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.commands.lifecycle import (
    ArchiveNoteUseCase,
    CreateNoteUseCase,
    DemoteNoteUseCase,
    PromoteNotesBatchUseCase,
    PromoteNoteUseCase,
    RenameNoteSlugUseCase,
    UnarchiveNoteUseCase,
)
from slipbox.application.dtos import CreateNoteDTO
from slipbox.domain.enums import SupportedLanguage
from slipbox.interfaces.mcp.tools import compact_note_result

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from slipbox.domain.repositories import CanvasRepository, NoteRepository
    from slipbox.domain.value_objects import MonotonicIdGenerator
    from slipbox.infrastructure.database.projector import SQLiteEventProjector


def register_lifecycle_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    canvas_repository: CanvasRepository,
    projector: SQLiteEventProjector,
    id_generator: MonotonicIdGenerator,
) -> None:
    """Registers lifecycle tools with the MCP server instance."""
    _register_creation_and_rename_tools(
        server=server,
        note_repository=note_repository,
        projector=projector,
        id_generator=id_generator,
    )
    _register_state_transition_tools(
        server=server,
        note_repository=note_repository,
        projector=projector,
    )


def _register_creation_and_rename_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
    id_generator: MonotonicIdGenerator,
) -> None:
    create_uc = CreateNoteUseCase(
        note_repository=note_repository,
        projector=projector,
        id_generator=id_generator,
    )
    rename_uc = RenameNoteSlugUseCase(
        note_repository=note_repository,
        projector=projector,
    )

    @server.tool()
    def create_note(
        title: str,
        subtitle: str | None = None,
        abstract: str | None = None,
        body: str = "",
        language: str = "pt",
        tags: list[str] | None = None,
        alias: list[str] | None = None,
        link_block: dict[str, str] | None = None,
        glossary_block: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Creates a new fleeting note in inbox/ with an auto-generated monotonic 14-digit ID."""
        dto = _build_create_note_dto(
            title=title,
            subtitle=subtitle,
            abstract=abstract,
            body=body,
            language=language,
            tags=tags,
            alias=alias,
            link_block=link_block,
            glossary_block=glossary_block,
        )
        result = create_uc.execute(dto=dto)
        return compact_note_result(result=result)

    @server.tool()
    def rename_note_slug(identifier: str, new_slug: str) -> dict[str, Any]:
        """Renames a note file slug and updates all incoming wikilinks and canvas references."""
        result = rename_uc.execute(identifier=identifier, new_slug=new_slug)
        return compact_note_result(result=result, changed={"slug": new_slug})


def _register_state_transition_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
) -> None:
    _register_promotion_tools(server=server, note_repository=note_repository, projector=projector)
    _register_archive_tools(server=server, note_repository=note_repository, projector=projector)


def _register_promotion_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
) -> None:
    promote_uc = PromoteNoteUseCase(note_repository=note_repository, projector=projector)
    promote_batch_uc = PromoteNotesBatchUseCase(note_repository=note_repository, projector=projector)
    demote_uc = DemoteNoteUseCase(note_repository=note_repository, projector=projector)

    @server.tool()
    def promote_note(identifier: str) -> dict[str, Any]:
        """Promotes a fleeting note from inbox/ to notes/ after full domain policy validation."""
        result = promote_uc.execute(identifier=identifier)
        return compact_note_result(result=result)

    @server.tool()
    def promote_notes(identifiers: list[str] | None = None, from_inbox: bool = False) -> dict[str, Any]:
        """Promotes multiple fleeting notes from inbox/ to notes/ in a single batch call."""
        result = promote_batch_uc.execute(identifiers=identifiers, from_inbox=from_inbox)
        return result.to_mcp_dict()

    @server.tool()
    def demote_note(identifier: str) -> dict[str, Any]:
        """Demotes a note from notes/ back to inbox/ for revisions."""
        result = demote_uc.execute(identifier=identifier)
        return compact_note_result(result=result)


def _register_archive_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    projector: SQLiteEventProjector,
) -> None:
    archive_uc = ArchiveNoteUseCase(note_repository=note_repository, projector=projector)
    unarchive_uc = UnarchiveNoteUseCase(note_repository=note_repository, projector=projector)

    @server.tool()
    def archive_note(identifier: str) -> dict[str, Any]:
        """Moves an inactive or deprecated note to archive/."""
        result = archive_uc.execute(identifier=identifier)
        return compact_note_result(result=result)

    @server.tool()
    def unarchive_note(identifier: str) -> dict[str, Any]:
        """Restores an archived note strictly to inbox/ for re-evaluation."""
        result = unarchive_uc.execute(identifier=identifier)
        return compact_note_result(result=result)


def _parse_language(language: str) -> SupportedLanguage:
    try:
        return SupportedLanguage(language.lower().strip())
    except ValueError:
        return SupportedLanguage.PT


def _build_create_note_dto(
    title: str,
    subtitle: str | None,
    abstract: str | None,
    body: str,
    language: str,
    tags: list[str] | None,
    alias: list[str] | None,
    link_block: dict[str, str] | None,
    glossary_block: dict[str, str] | None,
) -> CreateNoteDTO:
    return CreateNoteDTO(
        title=title,
        subtitle=subtitle,
        abstract=abstract,
        body=body,
        language=_parse_language(language),
        tags=tags or [],
        alias=alias or [],
        link_block=link_block or {},
        glossary_block=glossary_block or {},
    )
