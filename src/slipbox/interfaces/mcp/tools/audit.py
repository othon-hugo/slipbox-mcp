"""MCP tool handlers for policy compliance and structural auditing."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.queries.audit import (
    AuditBackmatterUseCase,
    AuditFileReferencesUseCase,
    AuditFrontmatterUseCase,
    AuditNoteUseCase,
)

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

    audit_note_uc = AuditNoteUseCase(note_repository=note_repository)
    audit_front_uc = AuditFrontmatterUseCase(note_repository=note_repository)
    audit_back_uc = AuditBackmatterUseCase(note_repository=note_repository)
    audit_refs_uc = AuditFileReferencesUseCase(query_service=query_service)

    @server.tool()
    def audit_note(identifier: str) -> dict[str, Any]:
        """Audits a note against permanent note policy rules (including backmatter-only links) and returns actionable diagnostics."""
        result = audit_note_uc.execute(identifier=identifier)
        return result.model_dump()

    @server.tool()
    def audit_frontmatter(identifier: str) -> dict[str, Any]:
        """Audits frontmatter schema, titles, abstract boundaries, and tags."""
        result = audit_front_uc.execute(identifier=identifier)
        return result.model_dump()

    @server.tool()
    def audit_backmatter(identifier: str) -> dict[str, Any]:
        """Audits link/glossary block density and checks that no inline links leak into body prose."""
        result = audit_back_uc.execute(identifier=identifier)
        return result.model_dump()

    @server.tool()
    def audit_file_references(folder: str = "all") -> dict[str, Any]:
        """Detects broken file references in notes across the vault."""
        result = audit_refs_uc.execute(folder=folder)
        return result.model_dump()
