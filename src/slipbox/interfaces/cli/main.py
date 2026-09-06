"""Command-line interface entrypoint for Slipbox MCP server."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from slipbox import __version__
from slipbox.application.services.normalization import NormalizeVaultFilenamesUseCase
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


def _validate_port(value: str) -> int:
    """Validates that the provided port is a valid TCP port number between 1 and 65535."""
    try:
        port = int(value)
        if not (1 <= port <= 65535):
            raise ValueError()
        return port
    except ValueError:
        raise argparse.ArgumentTypeError(f"Invalid port: {value!r}. Port must be an integer between 1 and 65535.")


class CliSchema(argparse.Namespace):
    """Schema defining strongly-typed command-line arguments for Slipbox MCP."""

    path: Path | None
    transport: str
    host: str
    port: int
    sync_db: bool
    normalize_filenames: bool
    log_level: str

    def __init__(
        self,
        *,
        path: Path | None = None,
        slipbox_path: Path | None = None,
        transport: str = "stdio",
        host: str = "127.0.0.1",
        port: int = 8000,
        sync_db: bool = False,
        normalize_filenames: bool = False,
        log_level: str = "INFO",
        **kwargs: object,
    ) -> None:
        resolved_path = path or slipbox_path
        super().__init__(
            path=resolved_path,
            transport=transport,
            host=host,
            port=port,
            sync_db=sync_db,
            normalize_filenames=normalize_filenames,
            log_level=log_level,
            **kwargs,
        )

    @property
    def slipbox_path(self) -> Path | None:
        """Backward-compatible alias for path."""
        return self.path

    def to_config(self) -> SlipboxConfig:
        """Constructs a SlipboxConfig instance from the vault path or environment."""
        if self.path is not None:
            return SlipboxConfig(vault_root=self.path)
        return SlipboxConfig.from_env()


class SlipboxArgumentParser(argparse.ArgumentParser):
    """Custom ArgumentParser for Slipbox MCP that parses into a typed CliSchema."""

    def parse_args(  # type: ignore[override]
        self,
        args: list[str] | None = None,
        namespace: argparse.Namespace | None = None,
    ) -> CliSchema:
        target = namespace if namespace is not None else CliSchema()
        return super().parse_args(args=args, namespace=target)  # type: ignore[return-value]


CliParserSchema = SlipboxArgumentParser


def create_parser() -> SlipboxArgumentParser:
    """Configures the command-line argument parser schema with grouped options and validation."""
    parser = SlipboxArgumentParser(
        prog="slipbox-mcp",
        description="Slipbox Zettelkasten Model Context Protocol (MCP) Server.",
        epilog=(
            "Examples:\n"
            "  slipbox-mcp --path ~/zettelkasten                # Run stdio MCP server for vault\n"
            "  slipbox-mcp -p ~/zettelkasten --sync-db          # Rebuild SQLite read model and exit\n"
            "  slipbox-mcp -p ./vault -t sse -H 0.0.0.0 -P 8080 # Run SSE MCP server on port 8080\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )

    vault_group = parser.add_argument_group("Vault & Storage Options")
    vault_group.add_argument(
        "-p",
        "-s",
        "--path",
        "--slipbox-path",
        type=Path,
        required=True,
        dest="path",
        metavar="VAULT_PATH",
        help="Path to the root directory of the slipbox vault.",
    )
    vault_group.add_argument(
        "--sync-db",
        action="store_true",
        help="Rebuild SQLite read model from vault markdown notes without running the server.",
    )
    vault_group.add_argument(
        "--normalize-filenames",
        action="store_true",
        help="Normalize non-conforming note filenames to clean kebab-case and update references.",
    )

    server_group = parser.add_argument_group("MCP Server Options")
    server_group.add_argument(
        "-t",
        "--transport",
        choices=["stdio", "sse", "streamable-http"],
        default="stdio",
        help="Transport protocol to use for the MCP server (default: %(default)s).",
    )
    server_group.add_argument(
        "-H",
        "--host",
        default="127.0.0.1",
        metavar="HOST",
        help="Host address to bind for network transports (default: %(default)s).",
    )
    server_group.add_argument(
        "-P",
        "--port",
        type=_validate_port,
        default=8000,
        metavar="PORT",
        help="Port number to bind for network transports (1-65535, default: %(default)s).",
    )

    logging_group = parser.add_argument_group("Logging & Diagnostics Options")
    logging_group.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Set the logging level (default: %(default)s).",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    """Executes the CLI command based on parsed arguments."""
    parser = create_parser()
    args = parser.parse_args(args=argv)
    config = args.to_config()

    if args.normalize_filenames:
        return _handle_normalize_filenames(config=config)

    if args.sync_db:
        return _handle_sync_db(config=config)

    return _run_server(args=args, config=config)


def _handle_normalize_filenames(config: SlipboxConfig) -> int:
    use_case = NormalizeVaultFilenamesUseCase(config=config)
    result = use_case.execute()
    if not result.success:
        sys.stderr.write(f"Error normalizing filenames: {result.error}\n")
        return 1

    data = result.data or {}
    renamed = data.get("renamed_count", 0)
    canvases = data.get("canvases_updated_count", 0)
    notes = data.get("notes_updated_count", 0)
    sys.stdout.write(
        f"Successfully normalized vault: {renamed} notes renamed, {notes} note wikilinks updated, {canvases} canvases updated.\n"
    )
    return _handle_sync_db(config=config)


def _handle_sync_db(config: SlipboxConfig) -> int:
    notes_count, canvases_count = sync_database(config=config)
    sys.stdout.write(f"Successfully synchronized database: {notes_count} notes and {canvases_count} canvases indexed.\n")
    return 0


def _run_server(args: CliSchema, config: SlipboxConfig) -> int:
    server = create_mcp_server(config=config)
    if args.transport == "stdio":
        server.run(transport="stdio")
    elif args.transport == "sse":
        server.run(transport="sse", host=args.host, port=args.port)
    elif args.transport == "streamable-http":
        server.run(transport="streamable-http", host=args.host, port=args.port)

    return 0


if __name__ == "__main__":
    sys.exit(main())
