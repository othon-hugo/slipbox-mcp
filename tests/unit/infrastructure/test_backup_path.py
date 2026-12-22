"""Unit tests for collision-free UTC timestamped backup path allocation."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from slipbox.infrastructure.filesystem.atomic_io import (
    MAX_BACKUP_COLLISION_ATTEMPTS,
    allocate_backup_path,
)


def test_allocate_backup_path_uses_utc_timestamp_format(tmp_path: Path) -> None:
    # Arrange
    target = tmp_path / "AGENTS.md"
    fixed_time = datetime(2026, 12, 22, 14, 15, 30, tzinfo=timezone.utc)

    # Act
    backup_path = allocate_backup_path(target_path=target, timestamp=fixed_time)

    # Assert
    assert backup_path == tmp_path / "AGENTS.md.bak.20261222T141530Z"


def test_allocate_backup_path_increments_suffix_on_collision(tmp_path: Path) -> None:
    # Arrange
    target = tmp_path / "mcp_config.json"
    fixed_time = datetime(2026, 12, 22, 14, 15, 30, tzinfo=timezone.utc)
    (tmp_path / "mcp_config.json.bak.20261222T141530Z").write_text("first", encoding="utf-8")
    (tmp_path / "mcp_config.json.bak.20261222T141530Z.1").write_text("second", encoding="utf-8")

    # Act
    backup_path = allocate_backup_path(target_path=target, timestamp=fixed_time)

    # Assert
    assert backup_path == tmp_path / "mcp_config.json.bak.20261222T141530Z.2"


def test_allocate_backup_path_raises_when_collision_limit_exhausted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    target = tmp_path / "AGENTS.md"
    fixed_time = datetime(2026, 12, 22, 14, 15, 30, tzinfo=timezone.utc)
    monkeypatch.setattr(
        "slipbox.infrastructure.filesystem.atomic_io.MAX_BACKUP_COLLISION_ATTEMPTS",
        2,
    )
    (tmp_path / "AGENTS.md.bak.20261222T141530Z").write_text("0", encoding="utf-8")
    (tmp_path / "AGENTS.md.bak.20261222T141530Z.1").write_text("1", encoding="utf-8")
    (tmp_path / "AGENTS.md.bak.20261222T141530Z.2").write_text("2", encoding="utf-8")

    # Act & Assert
    assert MAX_BACKUP_COLLISION_ATTEMPTS == 1000
    with pytest.raises(RuntimeError, match="Failed to allocate collision-free backup path"):
        allocate_backup_path(target_path=target, timestamp=fixed_time)
