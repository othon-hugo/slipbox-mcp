"""Integration tests for atomic filesystem operations and path security."""

from __future__ import annotations

from pathlib import Path

import pytest

from slipbox.infrastructure.filesystem.atomic_io import (
    MultiFileAtomicContext,
    atomic_write,
    safe_resolve_relative_path,
)


def test_safe_resolve_relative_path_accepts_valid_subpaths(tmp_path: Path) -> None:
    # Arrange
    vault = tmp_path / "vault"
    vault.mkdir()

    # Act
    resolved = safe_resolve_relative_path(vault_root=vault, relative_path="notes/20260530121554.estado.md")

    # Assert
    assert resolved == vault / "notes" / "20260530121554.estado.md"


@pytest.mark.parametrize(
    "invalid_path",
    [
        "/etc/passwd",
        "../outside.md",
        "notes/../../etc/shadow",
        "/home/dev/file.md",
    ],
)
def test_safe_resolve_relative_path_rejects_absolute_or_escaping_paths(tmp_path: Path, invalid_path: str) -> None:
    # Arrange
    vault = tmp_path / "vault"
    vault.mkdir()

    # Act & Assert
    with pytest.raises(ValueError, match="Path must be relative to vault root and cannot escape boundaries"):
        safe_resolve_relative_path(vault_root=vault, relative_path=invalid_path)


def test_atomic_write_creates_file_safely(tmp_path: Path) -> None:
    # Arrange
    target = tmp_path / "notes" / "test.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    content = "# Test\n\nContent"

    # Act
    atomic_write(target_path=target, content=content)

    # Assert
    assert target.exists()
    assert target.read_text(encoding="utf-8") == content


def test_multi_file_atomic_context_rolls_back_on_failure(tmp_path: Path) -> None:
    # Arrange
    file1 = tmp_path / "file1.txt"
    file2 = tmp_path / "file2.txt"
    file1.write_text("original-1", encoding="utf-8")
    file2.write_text("original-2", encoding="utf-8")

    # Act & Assert
    with pytest.raises(RuntimeError, match="Simulated crash"), MultiFileAtomicContext() as ctx:
        ctx.write(target_path=file1, content="modified-1")
        ctx.write(target_path=file2, content="modified-2")
        raise RuntimeError("Simulated crash")

    # Both files must have been rolled back to original content
    assert file1.read_text(encoding="utf-8") == "original-1"
    assert file2.read_text(encoding="utf-8") == "original-2"
