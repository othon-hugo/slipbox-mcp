"""Integration tests for full vault-kit installation, backups, and atomic rollback."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from slipbox.application.services.kit_provisioning import (
    VAULT_DEFAULT_CATEGORIES,
    ConflictPolicy,
    InstallScope,
    KitInstallRequest,
    KitRenderContext,
    apply_kit_plan,
    plan_kit_install,
)
from slipbox.infrastructure.assets.loader import VaultKitAssetLoader


def test_full_vault_kit_install_writes_all_thirteen_assets_and_preserves_links(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "my-vault"
    loader = VaultKitAssetLoader()
    request = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=VAULT_DEFAULT_CATEGORIES,
    )

    # Act
    plan = plan_kit_install(request=request, catalog=loader)
    result = apply_kit_plan(plan=plan)

    # Assert
    assert len(result.created) == 13
    assert (vault_dir / "AGENTS.md").exists()
    architect = vault_dir / ".agents" / "agents" / "slipbox-architect.md"
    workflow = vault_dir / ".agents" / "workflows" / "slipbox-note-authoring.md"
    assert architect.exists()
    assert workflow.exists()
    # Relative link ../workflows/slipbox-note-authoring.md resolves cleanly from agents/.
    assert (architect.parent / "../workflows/slipbox-note-authoring.md").resolve() == workflow.resolve()


def test_apply_kit_plan_rolls_back_all_written_files_on_mid_write_failure(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "rollback-vault"
    loader = VaultKitAssetLoader()
    request = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=VAULT_DEFAULT_CATEGORIES,
        conflict_policy=ConflictPolicy.SKIP_WITH_WARNING,
    )
    plan = plan_kit_install(request=request, catalog=loader)
    call_count = 0
    original_atomic_write = __import__(
        "slipbox.infrastructure.filesystem.atomic_io",
        fromlist=["atomic_write"],
    ).atomic_write

    def _flaky_write(target_path: Path, content: str) -> None:
        nonlocal call_count
        call_count += 1
        if call_count == 4:
            raise OSError("Simulated disk full")
        original_atomic_write(target_path=target_path, content=content)

    # Act & Assert
    with patch("slipbox.infrastructure.filesystem.atomic_io.atomic_write", side_effect=_flaky_write):
        with pytest.raises(OSError, match="Simulated disk full"):
            apply_kit_plan(plan=plan)

    assert not (vault_dir / "AGENTS.md").exists()
    assert not (vault_dir / ".agents" / ".slipbox-manifest.json").exists()


def test_full_vault_kit_install_renders_custom_binding_only_in_agents_md(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "law-vault"
    loader = VaultKitAssetLoader()
    request = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=VAULT_DEFAULT_CATEGORIES,
        render_context=KitRenderContext(
            server_name="slipbox-law",
            vault_domain="Brazilian Constitutional Law",
        ),
    )

    # Act
    plan = plan_kit_install(request=request, catalog=loader)
    result = apply_kit_plan(plan=plan)

    # Assert
    assert len(result.created) == 13
    agents_content = (vault_dir / "AGENTS.md").read_text(encoding="utf-8")
    assert "`slipbox-law`" in agents_content
    assert "Brazilian Constitutional Law" in agents_content
    assert "{{" not in agents_content
    assert "[INSERT DOMAIN TOPIC HERE]" not in agents_content

    for rel_path in result.created:
        if rel_path == "AGENTS.md":
            continue
        asset_text = (vault_dir / rel_path).read_text(encoding="utf-8")
        assert "{{" not in asset_text
        assert "slipbox-law" not in asset_text
        assert "vault.db" not in asset_text
        assert "--sync-db" not in asset_text
        assert "ask_question" not in asset_text
        assert "find_by_name" not in asset_text
