"""FastMCP server initialization, tool registration, and resource routing."""

from __future__ import annotations

import json

from mcp.server.mcpserver import MCPServer

from slipbox.application.dtos import NoteDTO, resolve_note_identifier
from slipbox.domain.value_objects import MonotonicIdGenerator, Slug
from slipbox.infrastructure.assets.loader import VaultKitAssetLoader
from slipbox.infrastructure.config import SlipboxConfig
from slipbox.infrastructure.database.connection import DatabaseConnectionManager
from slipbox.infrastructure.database.projector import SQLiteEventProjector
from slipbox.infrastructure.database.query_service import SQLiteQueryService
from slipbox.infrastructure.database.schema import initialize_schema
from slipbox.infrastructure.filesystem.repository import (
    FilesystemCanvasRepository,
    FilesystemNoteRepository,
)
from slipbox.infrastructure.parser.engine import AstEngine
from slipbox.infrastructure.parser.serializer import AstSerializer
from slipbox.interfaces.mcp.prompts import (
    SLIPBOX_SERVER_INSTRUCTIONS,
    register_workflow_prompts,
)
from slipbox.interfaces.mcp.tools.audit import register_audit_tools
from slipbox.interfaces.mcp.tools.blocks import register_block_tools
from slipbox.interfaces.mcp.tools.canvas import register_canvas_tools
from slipbox.interfaces.mcp.tools.inspection import register_inspection_tools
from slipbox.interfaces.mcp.tools.lifecycle import register_lifecycle_tools
from slipbox.interfaces.mcp.tools.normalization import register_normalization_tools
from slipbox.interfaces.mcp.tools.tracing import register_tracing_tools
from slipbox.interfaces.mcp.tools.updates import register_update_tools
from slipbox.interfaces.mcp.tools.vault import register_vault_tools


def create_mcp_server(config: SlipboxConfig | None = None) -> MCPServer:
    """Instantiates and configures the Slipbox MCP server with tools and resources."""
    app_config = config or SlipboxConfig.from_env()
    app_config.ensure_vault_structure()

    parser = AstEngine()
    serializer = AstSerializer()
    note_repository = FilesystemNoteRepository(
        config=app_config,
        parser=parser,
        serializer=serializer,
    )
    canvas_repository = FilesystemCanvasRepository(config=app_config)

    projector, query_service = _init_database(app_config=app_config)
    id_generator = MonotonicIdGenerator()

    server = MCPServer("slipbox-mcp", instructions=SLIPBOX_SERVER_INSTRUCTIONS)

    _register_all_tool_suites(
        server=server,
        config=app_config,
        note_repository=note_repository,
        canvas_repository=canvas_repository,
        projector=projector,
        query_service=query_service,
        id_generator=id_generator,
    )
    _register_resources(
        server=server,
        note_repository=note_repository,
        canvas_repository=canvas_repository,
        query_service=query_service,
    )
    register_workflow_prompts(server=server, asset_loader=VaultKitAssetLoader())

    return server


def _init_database(app_config: SlipboxConfig) -> tuple[SQLiteEventProjector, SQLiteQueryService]:
    conn_mgr = DatabaseConnectionManager(db_path=app_config.db_path)
    with conn_mgr.get_connection() as conn:
        initialize_schema(connection=conn)
    return SQLiteEventProjector(connection_manager=conn_mgr), SQLiteQueryService(connection_manager=conn_mgr)


def _register_all_tool_suites(
    server: MCPServer,
    config: SlipboxConfig,
    note_repository: FilesystemNoteRepository,
    canvas_repository: FilesystemCanvasRepository,
    projector: SQLiteEventProjector,
    query_service: SQLiteQueryService,
    id_generator: MonotonicIdGenerator,
) -> None:
    register_lifecycle_tools(
        server=server,
        note_repository=note_repository,
        canvas_repository=canvas_repository,
        projector=projector,
        id_generator=id_generator,
    )
    register_update_tools(server=server, note_repository=note_repository, projector=projector)
    register_block_tools(server=server, note_repository=note_repository, projector=projector)
    register_inspection_tools(server=server, note_repository=note_repository, canvas_repository=canvas_repository)
    register_tracing_tools(server=server, note_repository=note_repository, query_service=query_service)
    register_audit_tools(server=server, note_repository=note_repository, query_service=query_service)
    register_normalization_tools(server=server, config=config, note_repository=note_repository, projector=projector)
    register_canvas_tools(server=server, canvas_repository=canvas_repository, projector=projector)
    register_vault_tools(
        server=server,
        note_repository=note_repository,
        canvas_repository=canvas_repository,
        query_service=query_service,
        projector=projector,
    )


def _register_resources(
    server: MCPServer,
    note_repository: FilesystemNoteRepository,
    canvas_repository: FilesystemCanvasRepository,
    query_service: SQLiteQueryService,
) -> None:
    _register_note_resource(server=server, note_repository=note_repository)
    _register_canvas_resource(server=server, canvas_repository=canvas_repository)
    _register_vault_resources(server=server, query_service=query_service)


def _register_note_resource(
    server: MCPServer,
    note_repository: FilesystemNoteRepository,
) -> None:
    @server.resource("slipbox://notes/{identifier}")
    def note_resource(identifier: str) -> str:
        """Resource endpoint for reading a note by ID, slug, or relative path."""
        try:
            note = resolve_note_identifier(identifier=identifier, repository=note_repository)
            return json.dumps(NoteDTO.from_model(note=note).model_dump(exclude_none=True), separators=(",", ":"), ensure_ascii=False)
        except ValueError as exc:
            return json.dumps({"error": str(exc)}, separators=(",", ":"), ensure_ascii=False)


def _register_canvas_resource(
    server: MCPServer,
    canvas_repository: FilesystemCanvasRepository,
) -> None:
    @server.resource("slipbox://canvases/{name}")
    def canvas_resource(name: str) -> str:
        """Resource endpoint for reading an Obsidian JSON Canvas map."""
        try:
            slug = Slug.create(raw=name.removesuffix(".canvas"))
            canvas = canvas_repository.find_by_slug(slug=slug)
            if canvas is None:
                return json.dumps({"error": f"Canvas not found: {name}"}, separators=(",", ":"), ensure_ascii=False)
            return json.dumps(
                {
                    "slug": canvas.slug.value,
                    "title": canvas.title,
                    "nodes": [{"id": n.id, "type": n.type, "text": n.text, "file": n.file} for n in canvas.nodes],
                    "edges": [{"id": e.id, "from": e.from_node, "to": e.to_node, "label": e.label} for e in canvas.edges],
                },
                separators=(",", ":"),
                ensure_ascii=False,
            )
        except ValueError as exc:
            return json.dumps({"error": str(exc)}, separators=(",", ":"), ensure_ascii=False)


def _register_vault_resources(
    server: MCPServer,
    query_service: SQLiteQueryService,
) -> None:
    @server.resource("slipbox://vault/health")
    def vault_health_resource() -> str:
        """Resource endpoint for vault health and integrity statistics."""
        return json.dumps(query_service.inspect_vault_health(), separators=(",", ":"), ensure_ascii=False)

    @server.resource("slipbox://vault/taxonomy")
    def vault_taxonomy_resource() -> str:
        """Resource endpoint for vault tags frequency list."""
        return json.dumps(query_service.inspect_vault_taxonomy(), separators=(",", ":"), ensure_ascii=False)
