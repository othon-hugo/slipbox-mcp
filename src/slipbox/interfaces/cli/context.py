"""Shared dependency context for the slipbox-cli commands."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import cast

import typer

from slipbox.infrastructure.config import SlipboxConfig
from slipbox.infrastructure.database.connection import DatabaseConnectionManager
from slipbox.infrastructure.database.query_service import SQLiteQueryService
from slipbox.infrastructure.database.schema import initialize_schema
from slipbox.infrastructure.filesystem.repository import FilesystemNoteRepository
from slipbox.infrastructure.parser.engine import AstEngine
from slipbox.infrastructure.parser.serializer import AstSerializer


@dataclass
class CliContext:
    """Holds pre-built infrastructure objects for CLI command handlers."""

    config: SlipboxConfig
    note_repository: FilesystemNoteRepository
    query_service: SQLiteQueryService


def build_context(path: Path | None) -> CliContext:
    """Constructs a CliContext from a vault path or environment fallback."""
    config = SlipboxConfig(vault_root=path) if path is not None else SlipboxConfig.from_env()
    config.ensure_vault_structure()
    parser = AstEngine()
    serializer = AstSerializer()
    note_repository = FilesystemNoteRepository(config=config, parser=parser, serializer=serializer)
    conn_mgr = DatabaseConnectionManager(db_path=config.db_path)
    with conn_mgr.get_connection() as conn:
        initialize_schema(connection=conn)
    query_service = SQLiteQueryService(connection_manager=conn_mgr)
    return CliContext(config=config, note_repository=note_repository, query_service=query_service)


def get_cli_context(ctx: typer.Context) -> CliContext:
    """Lazily builds and caches CliContext only for commands that require a vault."""
    existing = ctx.obj.get("context")
    if isinstance(existing, CliContext):
        return existing

    slipbox_path = cast(Path | None, ctx.obj.get("slipbox_path"))
    built = build_context(path=slipbox_path)
    ctx.obj["context"] = built

    return built
