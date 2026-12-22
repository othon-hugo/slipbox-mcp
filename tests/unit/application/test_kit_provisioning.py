"""Unit tests for idempotent, fail-closed vault-kit provisioning service."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

import pytest

from slipbox.application.services.kit_provisioning import (
    DEFAULT_VAULT_DOMAIN,
    VAULT_DEFAULT_CATEGORIES,
    ConflictPolicy,
    FileAction,
    InstallScope,
    KitInstallRequest,
    KitProvisioningError,
    KitRenderContext,
    apply_kit_plan,
    inspect_kit_status,
    plan_kit_install,
    render_kit_template,
)
from slipbox.infrastructure.assets.loader import AssetCategory, KitAsset
from slipbox.infrastructure.clients.registry import ClientId


class _StubCatalog:
    def __init__(self, assets: tuple[KitAsset, ...]) -> None:
        self._assets = assets

    def list_assets(self) -> tuple[KitAsset, ...]:
        return self._assets


def _make_asset(logical_path: str, category: AssetCategory, content: str) -> KitAsset:
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    return KitAsset(logical_path=logical_path, category=category, content=content, sha256=digest)


def test_plan_and_apply_vault_install_creates_expected_layout_and_is_idempotent(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "vault"
    catalog = _StubCatalog(
        assets=(
            _make_asset(logical_path="AGENTS.template.md", category=AssetCategory.TEMPLATE, content="# Protocol\n"),
            _make_asset(logical_path="rules/slipbox-atomicity.md", category=AssetCategory.RULE, content="# Rule\n"),
            _make_asset(logical_path="skills/slipbox-mcp/SKILL.md", category=AssetCategory.SKILL, content="# Skill\n"),
        )
    )
    request = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=VAULT_DEFAULT_CATEGORIES,
    )

    # Act
    first_plan = plan_kit_install(request=request, catalog=catalog)
    first_result = apply_kit_plan(plan=first_plan)
    second_plan = plan_kit_install(request=request, catalog=catalog)
    second_result = apply_kit_plan(plan=second_plan)

    # Assert
    assert set(first_result.created) == {
        "AGENTS.md",
        ".agents/rules/slipbox-atomicity.md",
        ".agents/skills/slipbox-mcp/SKILL.md",
    }
    assert (vault_dir / "AGENTS.md").read_text(encoding="utf-8") == "# Protocol\n"
    assert (vault_dir / ".agents" / ".slipbox-manifest.json").exists()
    assert second_plan.has_mutations is False
    assert len(second_result.unchanged) == 3
    assert second_result.created == ()


def test_plan_updates_managed_unchanged_file_when_package_changes(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "vault"
    request = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=(AssetCategory.RULE,),
    )
    v1_catalog = _StubCatalog(assets=(_make_asset(logical_path="rules/slipbox-atomicity.md", category=AssetCategory.RULE, content="v1"),))
    apply_kit_plan(plan=plan_kit_install(request=request, catalog=v1_catalog))

    v2_catalog = _StubCatalog(assets=(_make_asset(logical_path="rules/slipbox-atomicity.md", category=AssetCategory.RULE, content="v2"),))

    # Act
    plan = plan_kit_install(request=request, catalog=v2_catalog)
    result = apply_kit_plan(plan=plan)

    # Assert
    assert result.updated == (".agents/rules/slipbox-atomicity.md",)
    assert (vault_dir / ".agents" / "rules" / "slipbox-atomicity.md").read_text(encoding="utf-8") == "v2"


def test_plan_preserves_customized_file_and_force_creates_non_colliding_backups(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "vault"
    catalog = _StubCatalog(assets=(_make_asset(logical_path="AGENTS.template.md", category=AssetCategory.TEMPLATE, content="packaged"),))
    base_request = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=(AssetCategory.TEMPLATE,),
    )
    apply_kit_plan(plan=plan_kit_install(request=base_request, catalog=catalog))
    agents_md = vault_dir / "AGENTS.md"
    agents_md.write_text("user custom edit 1", encoding="utf-8")

    # Act (default skip)
    skip_plan = plan_kit_install(request=base_request, catalog=catalog)

    # Assert (preserved with warning)
    assert skip_plan.operations[0].action == FileAction.CONFLICT_SKIP
    assert len(skip_plan.warnings) == 1
    assert agents_md.read_text(encoding="utf-8") == "user custom edit 1"

    # Act (two forced overwrites in the same second)
    fixed_ts = datetime(2026, 12, 22, 14, 30, 0, tzinfo=timezone.utc)
    force_request = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=(AssetCategory.TEMPLATE,),
        conflict_policy=ConflictPolicy.OVERWRITE_WITH_BACKUP,
    )
    first_force = apply_kit_plan(plan=plan_kit_install(request=force_request, catalog=catalog), timestamp=fixed_ts)
    agents_md.write_text("user custom edit 2", encoding="utf-8")
    second_force = apply_kit_plan(plan=plan_kit_install(request=force_request, catalog=catalog), timestamp=fixed_ts)

    # Assert (both backups preserved without overwriting each other)
    assert Path(first_force.backups_created[0]).read_text(encoding="utf-8") == "user custom edit 1"
    assert Path(second_force.backups_created[0]).read_text(encoding="utf-8") == "user custom edit 2"
    assert first_force.backups_created[0] != second_force.backups_created[0]
    assert agents_md.read_text(encoding="utf-8") == "packaged"


def test_plan_fails_closed_on_corrupted_manifest(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "vault"
    manifest_path = vault_dir / ".agents" / ".slipbox-manifest.json"
    manifest_path.parent.mkdir(parents=True)
    manifest_path.write_text("{corrupted-json", encoding="utf-8")
    catalog = _StubCatalog(assets=(_make_asset(logical_path="AGENTS.template.md", category=AssetCategory.TEMPLATE, content="packaged"),))
    request = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=(AssetCategory.TEMPLATE,),
    )

    # Act & Assert
    with pytest.raises(KitProvisioningError) as exc_info:
        plan_kit_install(request=request, catalog=catalog)

    assert exc_info.value.operation == "load_manifest"
    assert exc_info.value.target_path == manifest_path.resolve()


def test_inspect_kit_status_reports_customized_and_missing_files(tmp_path: Path) -> None:
    # Arrange
    global_dir = tmp_path / "global_client"
    catalog = _StubCatalog(
        assets=(
            _make_asset(logical_path="skills/slipbox-mcp/SKILL.md", category=AssetCategory.SKILL, content="skill-a"),
            _make_asset(logical_path="skills/slipbox-notes/SKILL.md", category=AssetCategory.SKILL, content="skill-b"),
        )
    )
    request = KitInstallRequest(
        target_root=global_dir,
        scope=InstallScope.GLOBAL,
        categories=(AssetCategory.SKILL,),
        client_id=ClientId.CURSOR,
    )
    skill_a_path = global_dir / "skills" / "slipbox-mcp" / "SKILL.md"
    skill_a_path.parent.mkdir(parents=True)
    skill_a_path.write_text("manual edit", encoding="utf-8")

    # Act
    report = inspect_kit_status(request=request, catalog=catalog)

    # Assert
    assert report.manifest_present is False
    assert report.customized == ("skills/slipbox-mcp/SKILL.md",)
    assert report.missing == ("skills/slipbox-notes/SKILL.md",)


def test_render_kit_template_substitutes_known_tokens_and_uses_default_domain() -> None:
    # Arrange
    template = "Server: {{MCP_SERVER_NAME}}\nDomain: {{VAULT_DOMAIN}}\n"
    context = KitRenderContext(server_name="slipbox-law")

    # Act
    rendered = render_kit_template(content=template, context=context)

    # Assert
    assert rendered == f"Server: slipbox-law\nDomain: {DEFAULT_VAULT_DOMAIN}\n"


def test_render_kit_template_fails_closed_on_unknown_token() -> None:
    # Arrange
    template = "Server: {{MCP_SERVER_NAME}}\nUnknown: {{UNSUPPORTED_TOKEN}}\n"
    context = KitRenderContext(server_name="slipbox-law")

    # Act & Assert
    with pytest.raises(KitProvisioningError) as exc_info:
        render_kit_template(content=template, context=context)

    assert exc_info.value.operation == "render_template"
    assert "UNSUPPORTED_TOKEN" in exc_info.value.message


def test_kit_render_context_rejects_invalid_server_name() -> None:
    # Act & Assert
    with pytest.raises(ValueError, match="Invalid MCP server name"):
        KitRenderContext(server_name="bad server name!")


def test_kit_install_request_rejects_render_context_for_global_scope(tmp_path: Path) -> None:
    # Act & Assert
    with pytest.raises(ValueError, match="vault scope"):
        KitInstallRequest(
            target_root=tmp_path / "global",
            scope=InstallScope.GLOBAL,
            categories=(AssetCategory.SKILL,),
            client_id=ClientId.CURSOR,
            render_context=KitRenderContext(server_name="slipbox-work"),
        )


def test_plan_and_apply_persists_render_context_and_reuses_it_on_subsequent_runs(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "vault"
    catalog = _StubCatalog(
        assets=(
            _make_asset(
                logical_path="AGENTS.template.md",
                category=AssetCategory.TEMPLATE,
                content="Server={{MCP_SERVER_NAME}} Domain={{VAULT_DOMAIN}}\n",
            ),
            _make_asset(
                logical_path="rules/slipbox-atomicity.md",
                category=AssetCategory.RULE,
                content="Literal {{MCP_SERVER_NAME}} untouched in non-template\n",
            ),
        )
    )
    initial_request = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=VAULT_DEFAULT_CATEGORIES,
        render_context=KitRenderContext(server_name="slipbox-law", vault_domain="Constitutional Law"),
    )

    # Act
    apply_kit_plan(plan=plan_kit_install(request=initial_request, catalog=catalog))
    followup_request = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=VAULT_DEFAULT_CATEGORIES,
    )
    followup_plan = plan_kit_install(request=followup_request, catalog=catalog)
    status = inspect_kit_status(request=followup_request, catalog=catalog)

    # Assert
    assert (vault_dir / "AGENTS.md").read_text(encoding="utf-8") == "Server=slipbox-law Domain=Constitutional Law\n"
    assert (vault_dir / ".agents" / "rules" / "slipbox-atomicity.md").read_text(encoding="utf-8") == ("Literal {{MCP_SERVER_NAME}} untouched in non-template\n")
    assert followup_plan.has_mutations is False
    assert status.up_to_date == ("AGENTS.md", ".agents/rules/slipbox-atomicity.md")
    assert status.render_context == KitRenderContext(server_name="slipbox-law", vault_domain="Constitutional Law")


def test_plan_updates_agents_md_when_server_name_changes_and_skips_when_customized(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "vault"
    catalog = _StubCatalog(
        assets=(
            _make_asset(
                logical_path="AGENTS.template.md",
                category=AssetCategory.TEMPLATE,
                content="Server={{MCP_SERVER_NAME}}\n",
            ),
        )
    )
    req_a = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=(AssetCategory.TEMPLATE,),
        render_context=KitRenderContext(server_name="slipbox-a"),
    )
    apply_kit_plan(plan=plan_kit_install(request=req_a, catalog=catalog))

    # Act (re-render to slipbox-b without manual edits)
    req_b = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=(AssetCategory.TEMPLATE,),
        render_context=KitRenderContext(server_name="slipbox-b"),
    )
    update_result = apply_kit_plan(plan=plan_kit_install(request=req_b, catalog=catalog))

    # Assert
    assert update_result.updated == ("AGENTS.md",)
    assert (vault_dir / "AGENTS.md").read_text(encoding="utf-8") == "Server=slipbox-b\n"

    # Arrange (manual edit on disk)
    (vault_dir / "AGENTS.md").write_text("manual user override\n", encoding="utf-8")
    req_c = KitInstallRequest(
        target_root=vault_dir,
        scope=InstallScope.VAULT,
        categories=(AssetCategory.TEMPLATE,),
        render_context=KitRenderContext(server_name="slipbox-c"),
    )

    # Act
    conflict_plan = plan_kit_install(request=req_c, catalog=catalog)

    # Assert
    assert conflict_plan.operations[0].action == FileAction.CONFLICT_SKIP
