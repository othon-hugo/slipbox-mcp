"""Command-line interface entrypoint for Slipbox MCP server."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from slipbox import __version__
from slipbox.infrastructure.config import SlipboxConfig
from slipbox.infrastructure.database.connection import DatabaseConnectionManager
from slipbox.infrastructure.database.projector import SQLiteEventProjector
from slipbox.infrastructure.database.schema import initialize_schema
from slipbox.infrastructure.filesystem.repository import (
    FilesystemCanvasRepository,
    FilesystemNoteRepository,
)
from slipbox.infrastructure.parser.engine import AstEngine
from slipbox.infrastructure.parser.serializer import AstSerializer
from slipbox.interfaces.mcp.server import create_mcp_server


def sync_database(config: SlipboxConfig) -> tuple[int, int]:
    """Scans vault markdown files and canvas maps to rebuild the SQLite read model."""
    config.ensure_vault_structure()

    parser = AstEngine()
    serializer = AstSerializer()
    note_repo = FilesystemNoteRepository(
        config=config,
        parser=parser,
        serializer=serializer,
    )
    canvas_repo = FilesystemCanvasRepository(config=config)

    db_mgr = DatabaseConnectionManager(db_path=config.db_path)
    with db_mgr.get_connection() as conn:
        initialize_schema(connection=conn)

    projector = SQLiteEventProjector(connection_manager=db_mgr)

    notes = note_repo.list_all()
    canvases = canvas_repo.list_all()
    projector.rebuild_vault(notes=notes, canvases=canvases)

    return len(notes), len(canvases)


def create_parser() -> argparse.ArgumentParser:
    """Configures the command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="slipbox-mcp",
        description="Slipbox Zettelkasten Model Context Protocol (MCP) Server.",
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    parser.add_argument(
        "--slipbox-path",
        type=Path,
        default=None,
        help="Path to the root of the slipbox vault directory.",
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="Transport protocol to use for the MCP server (default: stdio).",
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host address to bind for network transports (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port number to bind for network transports (default: 8000).",
    )
    parser.add_argument(
        "--sync-db",
        action="store_true",
        help="Rebuild SQLite read model from vault markdown notes without running the server.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Executes the CLI command based on parsed arguments."""
    parser = create_parser()
    args = parser.parse_args(args=argv)

    vault_root = args.slipbox_path or Path.cwd()
    config = SlipboxConfig(vault_root=vault_root)

    if args.sync_db:
        notes_count, canvases_count = sync_database(config=config)
        sys.stdout.write(
            f"Successfully synchronized database: {notes_count} notes and {canvases_count} canvases indexed.\n"
        )
        return 0

    server = create_mcp_server(config=config)
    if args.transport == "stdio":
        server.run(transport="stdio")
    elif args.transport == "sse":
        server.settings.host = args.host
        server.settings.port = args.port
        server.run(transport="sse")
    elif args.transport == "streamable-http":
        server.settings.host = args.host
        server.settings.port = args.port
        server.run(transport="streamable-http")

    return 0


if __name__ == "__main__":
    sys.exit(main())
