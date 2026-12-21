"""MCP tool handlers for policy compliance and structural auditing."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.queries.audit import (
    AuditBackmatterUseCase,
    AuditFileReferencesUseCase,
    AuditFrontmatterUseCase,
    AuditNotesBatchUseCase,
    AuditNoteUseCase,
)
from slipbox.domain.policies import RECOMMENDED_PROSE_LENGTH_DEFAULT

if TYPE_CHECKING:
    from mcp.server.mcpserver import MCPServer

    from slipbox.domain.repositories import NoteRepository
    from slipbox.infrastructure.database.query_service import SQLiteQueryService


def register_audit_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    query_service: SQLiteQueryService,
) -> None:
    """Registers audit tools with the MCP server instance."""
    _register_note_audit_tools(server=server, note_repository=note_repository)
    _register_vault_audit_tools(server=server, note_repository=note_repository, query_service=query_service)


def _register_note_audit_tools(
    server: MCPServer,
    note_repository: NoteRepository,
) -> None:
    audit_note_uc = AuditNoteUseCase(note_repository=note_repository)
    audit_notes_uc = AuditNotesBatchUseCase(note_repository=note_repository)
    audit_front_uc = AuditFrontmatterUseCase(note_repository=note_repository)

    @server.tool()
    def audit_note(identifier: str) -> dict[str, Any]:
        """Audits a note against permanent note policy rules (including backmatter-only links) and returns actionable diagnostics."""
        result = audit_note_uc.execute(identifier=identifier)
        return result.to_mcp_dict()

    @server.tool()
    def audit_notes(
        identifiers: list[str] | None = None,
        folder: str = "inbox",
        min_chars: int = RECOMMENDED_PROSE_LENGTH_DEFAULT,
    ) -> dict[str, Any]:
        """Audits multiple notes (by identifiers or folder) in one compact batch call, reporting char counts, depth floor, and policy errors."""
        result = audit_notes_uc.execute(identifiers=identifiers, folder=folder, min_chars=min_chars)
        return result.to_mcp_dict()

    @server.tool()
    def audit_frontmatter(identifier: str) -> dict[str, Any]:
        """Audits frontmatter schema, titles, abstract boundaries, and tags."""
        result = audit_front_uc.execute(identifier=identifier)
        return result.to_mcp_dict()


def _register_vault_audit_tools(
    server: MCPServer,
    note_repository: NoteRepository,
    query_service: SQLiteQueryService,
) -> None:
    audit_back_uc = AuditBackmatterUseCase(note_repository=note_repository)
    audit_refs_uc = AuditFileReferencesUseCase(query_service=query_service)

    @server.tool()
    def audit_backmatter(identifier: str) -> dict[str, Any]:
        """Audits link/glossary block density and checks that no inline links leak into body prose."""
        result = audit_back_uc.execute(identifier=identifier)
        return result.to_mcp_dict()

    @server.tool()
    def audit_file_references(folder: str = "all") -> dict[str, Any]:
        """Detects broken file references in notes across the vault."""
        result = audit_refs_uc.execute(folder=folder)
        return result.to_mcp_dict()
