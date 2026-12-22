"""Vault-kit asset provisioning commands for slipbox-cli (list, status, install)."""

from __future__ import annotations

from pathlib import Path
from typing import NoReturn, Optional

import typer

from slipbox.application.dtos import ToolResult
from slipbox.application.services.kit_provisioning import (
    VAULT_DEFAULT_CATEGORIES,
    ConflictPolicy,
    InstallScope,
    KitInstallRequest,
    KitProvisioningError,
    KitRenderContext,
    apply_kit_plan,
    inspect_kit_status,
    plan_kit_install,
)
from slipbox.application.services.mcp_config import DEFAULT_SERVER_NAME
from slipbox.infrastructure.assets.loader import (
    AssetCategory,
    KitAssetLoadError,
    VaultKitAssetLoader,
)
from slipbox.infrastructure.clients.registry import (
    ClientId,
    get_client_spec,
    resolve_global_asset_root,
)
from slipbox.infrastructure.config import SlipboxConfig
from slipbox.interfaces.cli.output import print_error, print_result

__all__ = ["kit_app"]

kit_app = typer.Typer(
    name="kit",
    help="Provision and inspect distributable vault-kit agent assets (local vault or global client).",
    no_args_is_help=True,
)


@kit_app.command("list")
def kit_list(ctx: typer.Context) -> None:
    """List all packaged vault-kit assets available in this installation."""
    as_json = bool(ctx.obj.get("as_json", True))

    try:
        assets = VaultKitAssetLoader().list_assets()
    except KitAssetLoadError as exc:
        _fail_with_hint(message=exc.message, hint=exc.actionable_hint, as_json=as_json)

    items = [
        {
            "logical_path": asset.logical_path,
            "category": asset.category.value,
            "sha256": asset.sha256,
            "size_bytes": len(asset.content.encode("utf-8")),
        }
        for asset in assets
    ]
    print_result(result=ToolResult(success=True, data={"count": len(items), "assets": items}), as_json=as_json)


@kit_app.command("status")
def kit_status(
    ctx: typer.Context,
    scope: InstallScope = typer.Option(InstallScope.VAULT, "--scope", help="Target scope: vault or global."),
    path: Optional[Path] = typer.Option(None, "-p", "--path", help="Vault root directory (vault scope)."),
    client: Optional[ClientId] = typer.Option(None, "--client", help="Target client (global scope)."),
    include_rules: bool = typer.Option(False, "--include-rules", help="Include always-on rules in global scope."),
    server_name: Optional[str] = typer.Option(None, "--server-name", help="Expected MCP server name in AGENTS.md (vault scope)."),
    domain: Optional[str] = typer.Option(None, "--domain", help="Expected vault domain description in AGENTS.md (vault scope)."),
) -> None:
    """Compare installed assets against the packaged vault-kit version."""
    as_json = bool(ctx.obj.get("as_json", True))
    request = _build_install_request_or_exit(
        ctx=ctx,
        scope=scope,
        path=path,
        client=client,
        include_rules=include_rules,
        force=False,
        server_name=server_name,
        domain=domain,
        as_json=as_json,
    )
    if request is None:
        return

    try:
        report = inspect_kit_status(request=request, catalog=VaultKitAssetLoader())
    except (KitAssetLoadError, KitProvisioningError) as exc:
        _fail_with_hint(message=exc.message, hint=exc.actionable_hint, as_json=as_json)

    data = {
        "target_root": str(report.target_root),
        "manifest_present": report.manifest_present,
        "installed_version": report.installed_version,
        "current_version": report.current_version,
        "render_context": report.render_context.to_dict() if report.render_context is not None else None,
        "up_to_date": list(report.up_to_date),
        "outdated": list(report.outdated),
        "missing": list(report.missing),
        "customized": list(report.customized),
        "orphaned_manifest_entries": list(report.orphaned_manifest_entries),
    }
    print_result(result=ToolResult(success=True, data=data), as_json=as_json)


@kit_app.command("install")
def kit_install(
    ctx: typer.Context,
    scope: InstallScope = typer.Option(InstallScope.VAULT, "--scope", help="Target scope: vault or global."),
    path: Optional[Path] = typer.Option(None, "-p", "--path", help="Vault root directory (vault scope)."),
    client: Optional[ClientId] = typer.Option(None, "--client", help="Target client (global scope)."),
    include_rules: bool = typer.Option(False, "--include-rules", help="Include always-on rules in global scope."),
    server_name: Optional[str] = typer.Option(None, "--server-name", help="MCP server name bound into AGENTS.md (vault scope)."),
    domain: Optional[str] = typer.Option(None, "--domain", help="Vault domain topic bound into AGENTS.md (vault scope)."),
    force: bool = typer.Option(False, "--force", help="Overwrite customized files after creating a timestamped backup."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview planned changes without writing to disk."),
) -> None:
    """Install or update vault-kit agent assets idempotently."""
    as_json = bool(ctx.obj.get("as_json", True))
    request = _build_install_request_or_exit(
        ctx=ctx,
        scope=scope,
        path=path,
        client=client,
        include_rules=include_rules,
        force=force,
        server_name=server_name,
        domain=domain,
        as_json=as_json,
    )
    if request is None:
        return

    try:
        plan = plan_kit_install(request=request, catalog=VaultKitAssetLoader())
    except (KitAssetLoadError, KitProvisioningError) as exc:
        _fail_with_hint(message=exc.message, hint=exc.actionable_hint, as_json=as_json)

    if dry_run:
        _emit_dry_run_plan(plan=plan, as_json=as_json)
        return

    result = apply_kit_plan(plan=plan)
    data = {
        "target_root": str(result.target_root),
        "manifest_path": str(result.manifest_path),
        "render_context": plan.render_context.to_dict() if plan.render_context is not None else None,
        "created": list(result.created),
        "updated": list(result.updated),
        "unchanged": list(result.unchanged),
        "skipped_conflicts": list(result.skipped_conflicts),
        "overwritten": list(result.overwritten),
        "backups_created": list(result.backups_created),
    }
    print_result(
        result=ToolResult(success=True, data=data, warnings=list(result.warnings)),
        as_json=as_json,
    )


def _build_install_request_or_exit(
    ctx: typer.Context,
    scope: InstallScope,
    path: Path | None,
    client: ClientId | None,
    include_rules: bool,
    force: bool,
    server_name: str | None,
    domain: str | None,
    as_json: bool,
) -> KitInstallRequest | None:
    conflict_policy = ConflictPolicy.OVERWRITE_WITH_BACKUP if force else ConflictPolicy.SKIP_WITH_WARNING

    if scope == InstallScope.VAULT:
        vault_root = _resolve_vault_root(ctx=ctx, path=path)
        render_context = _build_render_context_or_exit(server_name=server_name, domain=domain, as_json=as_json)
        return KitInstallRequest(
            target_root=vault_root,
            scope=InstallScope.VAULT,
            categories=VAULT_DEFAULT_CATEGORIES,
            conflict_policy=conflict_policy,
            render_context=render_context,
        )

    _reject_vault_only_options_for_global(server_name=server_name, domain=domain, as_json=as_json)

    return _build_global_install_request(
        client=client,
        include_rules=include_rules,
        conflict_policy=conflict_policy,
        as_json=as_json,
    )


def _build_render_context_or_exit(
    server_name: str | None,
    domain: str | None,
    as_json: bool,
) -> KitRenderContext | None:
    if server_name is None and domain is None:
        return None

    try:
        return KitRenderContext(
            server_name=server_name if server_name is not None else DEFAULT_SERVER_NAME,
            vault_domain=domain,
        )
    except ValueError as exc:
        _fail_with_hint(
            message=str(exc),
            hint="Pass a valid --server-name matching [a-zA-Z0-9][a-zA-Z0-9._-]{0,63}.",
            as_json=as_json,
        )


def _reject_vault_only_options_for_global(
    server_name: str | None,
    domain: str | None,
    as_json: bool,
) -> None:
    if server_name is None and domain is None:
        return

    _fail_with_hint(
        message="Options '--server-name' and '--domain' are only supported for '--scope vault'.",
        hint="Global kit assets are server-agnostic and shared across all vaults. Configure per-vault bindings via 'slipbox-cli kit install --scope vault -p <vault> --server-name <name>'.",
        as_json=as_json,
    )


def _build_global_install_request(
    client: ClientId | None,
    include_rules: bool,
    conflict_policy: ConflictPolicy,
    as_json: bool,
) -> KitInstallRequest | None:
    if client is None:
        _fail_with_hint(
            message="Option '--client' is required when '--scope global' is selected.",
            hint="Pass --client with one of: antigravity, claude-desktop, claude-code, cursor, vscode.",
            as_json=as_json,
        )

    asset_root = resolve_global_asset_root(client_id=client)
    if asset_root is None:
        hint = f"Client '{client.value}' has no standard global skills directory on disk. Slipbox MCP exposes instructions and workflow prompts natively via the MCP protocol."
        print_result(
            result=ToolResult(success=True, data={"client": client.value, "disk_assets_supported": False}, actionable_hint=hint),
            as_json=as_json,
        )
        return None

    categories = _resolve_global_categories(client=client, include_rules=include_rules)

    return KitInstallRequest(
        target_root=asset_root,
        scope=InstallScope.GLOBAL,
        categories=categories,
        conflict_policy=conflict_policy,
        client_id=client,
    )


def _resolve_global_categories(client: ClientId, include_rules: bool) -> tuple[AssetCategory, ...]:
    spec = get_client_spec(client_id=client)
    if include_rules:
        return spec.global_asset_categories + spec.optional_global_categories

    return spec.global_asset_categories


def _resolve_vault_root(ctx: typer.Context, path: Path | None) -> Path:
    effective_path = path or ctx.obj.get("slipbox_path")
    if effective_path is not None:
        return Path(effective_path).resolve()

    return SlipboxConfig.from_env().vault_root


def _emit_dry_run_plan(plan: object, as_json: bool) -> None:
    from slipbox.application.services.kit_provisioning import KitProvisionPlan

    assert isinstance(plan, KitProvisionPlan)
    operations = [
        {
            "destination": op.destination_relative_path,
            "action": op.action.value,
        }
        for op in plan.operations
    ]
    data = {
        "dry_run": True,
        "target_root": str(plan.target_root),
        "manifest_path": str(plan.manifest_path),
        "has_mutations": plan.has_mutations,
        "operations": operations,
    }
    print_result(
        result=ToolResult(success=True, data=data, warnings=list(plan.warnings)),
        as_json=as_json,
    )


def _fail_with_hint(message: str, hint: str, as_json: bool) -> NoReturn:
    if as_json:
        print_result(
            result=ToolResult(success=False, error=message, actionable_hint=hint),
            as_json=True,
        )
        raise typer.Exit(code=1)

    print_error(f"{message} ({hint})")
    raise typer.Exit(code=1)
