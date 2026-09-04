"""
Command-line interface (CLI) entrypoint for the Slipbox MCP Server.
Parses CLI flags, initializes configuration, and launches the MCP transport.
"""

import argparse
import logging
import sys
from typing import Final

from slipbox_mcp.config import SlipboxConfig
from slipbox_mcp.server import create_server
from slipbox_mcp.vault import SlipboxVault

# [Constants & Invariants]

DEFAULT_TRANSPORT: Final[str] = "stdio"
DEFAULT_HOST: Final[str] = "127.0.0.1"
DEFAULT_PORT: Final[int] = 8000

logger = logging.getLogger("slipbox_mcp.cli")


# [Public CLI Entrypoint]


def main() -> None:
    """Parses arguments and runs the Slipbox MCP server."""
    _configure_logging()

    parser = argparse.ArgumentParser(
        description="Slipbox MCP Server: Granular search and integrity-preserving note management.",
    )
    parser.add_argument(
        "--slipbox-path",
        type=str,
        default=None,
        help="Path to the Slipbox root directory (defaults to SLIPBOX_PATH or current working directory).",
    )
    parser.add_argument(
        "--sync-db",
        action="store_true",
        help="Synchronize the SQLite database index (vault/vault.db) with the filesystem and exit.",
    )
    parser.add_argument(
        "--transport",
        type=str,
        choices=["stdio", "sse"],
        default=DEFAULT_TRANSPORT,
        help=f"Transport protocol (default: {DEFAULT_TRANSPORT}).",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=DEFAULT_HOST,
        help=f"Host address for SSE transport (default: {DEFAULT_HOST}).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"Port number for SSE transport (default: {DEFAULT_PORT}).",
    )

    args = parser.parse_args()

    config = SlipboxConfig(root_path=args.slipbox_path)
    if not config.is_valid_vault():
        logger.warning(
            "Configured path '%s' does not contain expected Slipbox directories. Auto-creating them.",
            config.root_path,
        )
        config.ensure_directories_exist()

    if args.sync_db:
        vault = SlipboxVault(config=config)
        vault.sync_index(force=True)
        stats = vault.database.get_vault_stats()
        print(f"Database synchronized successfully at: {config.database_path}")
        print(f"Notes indexed: {stats['total_notes']} ({stats['inbox_notes']} inbox, {stats['permanent_notes']} permanent), Canvases: {stats['total_canvases']}")
        sys.exit(0)

    server = create_server(config=config)

    if args.transport == "sse":
        server.run(transport="sse")
    else:
        server.run(transport="stdio")


# [Internal Helpers]


def _configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="[%(levelname)s] %(asctime)s - %(name)s - %(message)s",
        handlers=[logging.StreamHandler(sys.stderr)],
    )


__all__: Final[list[str]] = [
    "DEFAULT_HOST",
    "DEFAULT_PORT",
    "DEFAULT_TRANSPORT",
    "main",
]


if __name__ == "__main__":
    main()
