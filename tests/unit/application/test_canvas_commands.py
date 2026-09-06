"""Unit tests for canvas map creation use case."""

from __future__ import annotations

from pathlib import Path

from slipbox.application.commands.canvas import CreateCanvasUseCase
from slipbox.application.queries.inspection import ReadCanvasUseCase
from slipbox.domain.value_objects import Slug
from slipbox.infrastructure.config import SlipboxConfig
from slipbox.infrastructure.database.connection import DatabaseConnectionManager
from slipbox.infrastructure.database.projector import SQLiteEventProjector
from slipbox.infrastructure.database.schema import initialize_schema
from slipbox.infrastructure.filesystem.repository import FilesystemCanvasRepository


def test_create_and_read_canvas(tmp_path: Path) -> None:
    config = SlipboxConfig(vault_root=tmp_path / "vault")
    config.ensure_vault_structure()

    canvas_repo = FilesystemCanvasRepository(config=config)
    db_mgr = DatabaseConnectionManager(db_path=config.db_path)
    with db_mgr.get_connection() as conn:
        initialize_schema(connection=conn)
    projector = SQLiteEventProjector(connection_manager=db_mgr)

    create_uc = CreateCanvasUseCase(canvas_repository=canvas_repo, projector=projector)
    read_uc = ReadCanvasUseCase(canvas_repository=canvas_repo)

    result = create_uc.execute(
        title="Mapa de Conceitos",
        slug="mapa-conceitos",
        nodes=[
            {"id": "node-1", "type": "text", "text": "Ideia inicial"},
            {"id": "node-2", "type": "file", "file": "notes/20260530121554.estado.md"},
        ],
        edges=[
            {"id": "edge-1", "from_node": "node-1", "to_node": "node-2", "label": "origina"},
        ],
    )

    assert result.success is True
    assert result.data is not None
    assert result.data["slug"] == "mapa-conceitos"
    assert result.data["nodes_count"] == 2

    # Verify canvas file exists on disk
    loaded = canvas_repo.find_by_slug(Slug(value="mapa-conceitos"))
    assert loaded is not None
    assert len(loaded.nodes) == 2
    assert len(loaded.edges) == 1

    # Read canvas use case
    read_res = read_uc.execute(name="mapa-conceitos")
    assert read_res.success is True
    assert read_res.data is not None
    assert read_res.data["title"] == "Mapa de Conceitos"
    assert len(read_res.data["nodes"]) == 2
