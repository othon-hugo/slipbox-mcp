"""Unit tests for VaultKitAssetLoader and YAML frontmatter stripping."""

from __future__ import annotations

from pathlib import Path

import pytest

from slipbox.infrastructure.assets.loader import (
    AssetCategory,
    KitAssetLoadError,
    VaultKitAssetLoader,
    strip_yaml_frontmatter,
)


def test_asset_loader_discovers_all_thirteen_vault_kit_assets() -> None:
    # Arrange
    loader = VaultKitAssetLoader()

    # Act
    assets = loader.list_assets()

    # Assert
    assert isinstance(assets, tuple)
    assert len(assets) == 13
    logical_paths = [asset.logical_path for asset in assets]
    assert logical_paths == sorted(logical_paths)
    assert "AGENTS.template.md" in logical_paths
    assert "agents/slipbox-architect.md" in logical_paths
    assert "skills/slipbox-mcp/SKILL.md" in logical_paths
    assert "workflows/slipbox-note-authoring.md" in logical_paths


def test_asset_loader_fails_closed_when_packaged_resource_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    monkeypatch.setattr("slipbox.infrastructure.assets.loader._locate_packaged_root", lambda: None)
    loader = VaultKitAssetLoader()

    # Act & Assert
    with pytest.raises(KitAssetLoadError) as exc_info:
        loader.list_assets()

    assert "slipbox/_assets/vault_kit" in exc_info.value.message


def test_asset_loader_classifies_categories_correctly() -> None:
    # Arrange
    loader = VaultKitAssetLoader()

    # Act
    by_path = {asset.logical_path: asset.category for asset in loader.list_assets()}

    # Assert
    assert by_path["AGENTS.template.md"] == AssetCategory.TEMPLATE
    assert by_path["agents/slipbox-architect.md"] == AssetCategory.AGENT
    assert by_path["rules/slipbox-atomicity.md"] == AssetCategory.RULE
    assert by_path["skills/slipbox-notes/SKILL.md"] == AssetCategory.SKILL
    assert by_path["workflows/slipbox-note-review.md"] == AssetCategory.WORKFLOW


def test_asset_loader_fails_fast_on_missing_override_directory(tmp_path: Path) -> None:
    # Arrange
    missing_dir = tmp_path / "does-not-exist"
    loader = VaultKitAssetLoader(root_override=missing_dir)

    # Act & Assert
    with pytest.raises(KitAssetLoadError) as exc_info:
        loader.list_assets()

    assert "does not exist" in exc_info.value.message
    assert exc_info.value.actionable_hint


def test_asset_loader_get_workflow_body_strips_frontmatter() -> None:
    # Arrange
    loader = VaultKitAssetLoader()

    # Act
    body = loader.get_workflow_body(workflow_name="slipbox-note-authoring")

    # Assert
    assert not body.startswith("---")
    assert body.startswith("# Workflow: Note Authoring")


def test_strip_yaml_frontmatter_preserves_markdown_without_frontmatter() -> None:
    # Arrange
    raw = "# Plain Heading\n\nBody text.\n"

    # Act
    result = strip_yaml_frontmatter(content=raw)

    # Assert
    assert result == "# Plain Heading\n\nBody text."
