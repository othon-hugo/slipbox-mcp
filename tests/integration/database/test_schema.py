"""Integration tests for SQLite read model schema and WAL mode."""

from __future__ import annotations

from pathlib import Path

from slipbox.infrastructure.database.connection import DatabaseConnectionManager
from slipbox.infrastructure.database.schema import initialize_schema


def test_database_initializes_with_wal_mode_and_foreign_keys(tmp_path: Path) -> None:
    # Arrange
    db_file = tmp_path / ".slipbox.db"
    manager = DatabaseConnectionManager(db_path=db_file)

    # Act
    with manager.get_connection() as conn:
        initialize_schema(connection=conn)
        cursor = conn.cursor()

        # Assert WAL mode
        journal_mode = cursor.execute("PRAGMA journal_mode;").fetchone()[0]
        assert journal_mode.lower() == "wal"

        # Assert foreign keys
        foreign_keys = cursor.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert foreign_keys == 1

        # Assert tables created
        tables = [row[0] for row in cursor.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
        assert "notes" in tables
        assert "note_tags" in tables
        assert "note_aliases" in tables
        assert "note_links" in tables
        assert "note_glossary" in tables
        assert "canvas_maps" in tables
