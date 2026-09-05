"""Global Pytest fixtures for Slipbox test suite."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def empty_vault_dir(tmp_path: Path) -> Path:
    """Creates a clean temporary vault directory structure."""

    vault = tmp_path / "test_vault"
    vault.mkdir(parents=True, exist_ok=True)

    (vault / "inbox").mkdir()
    (vault / "notes").mkdir()
    (vault / "archive").mkdir()
    (vault / "maps").mkdir()

    return vault
