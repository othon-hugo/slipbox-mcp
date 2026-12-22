"""Application service for rebuilding the SQLite read model from vault files."""

from __future__ import annotations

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

__all__ = ["sync_database"]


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
