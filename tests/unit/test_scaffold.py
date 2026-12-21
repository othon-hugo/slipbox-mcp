"""Smoke test for project scaffolding."""

from __future__ import annotations

import slipbox


def test_package_version_defined() -> None:
    # Arrange & Act
    version = slipbox.__version__

    # Assert
    assert version == "0.4.0-beta.1"
