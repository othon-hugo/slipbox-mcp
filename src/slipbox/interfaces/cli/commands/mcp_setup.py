"""MCP client configuration commands for slipbox-cli (clients, snippet, configure)."""

from __future__ import annotations

from pathlib import Path
from typing import NoReturn, Optional

import typer

from slipbox.application.dtos import ToolResult
from slipbox.application.services.mcp_config import (
    DEFAULT_SERVER_NAME,
    BackupPolicy,
    LauncherMode,
    McpConfigurationError,
    McpConfigureRequest,
    build_server_entry,
    plan_mcp_config_merge,
    resolve_server_command,
    write_mcp_config,
)
from slipbox.infrastructure.clients.registry import (
    CLIENT_SPECS,
    ClientId,
    McpScope,
    get_client_spec,
    resolve_global_asset_root,
    resolve_mcp_config_path,
)
from slipbox.infrastructure.config import SlipboxConfig
from slipbox.interfaces.cli.output import print_error, print_result

__all__ = ["mcp_app"]

mcp_app = typer.Typer(
    name="mcp",
    help="Generate snippets and safely configure MCP server entries in AI clients and IDEs.",
    no_args_is_help=True,
)


@mcp_app.command("clients")
def mcp_clients(ctx: typer.Context) -> None:
    """List supported MCP clients, resolved global config paths, and capabilities."""
    as_json = bool(ctx.obj.get("as_json", True))
    entries = []

    for client_id, spec in CLIENT_SPECS.items():
        global_mcp_path = resolve_mcp_config_path(client_id=client_id, scope=McpScope.GLOBAL)
        global_asset_root = resolve_global_asset_root(client_id=client_id)
        entries.append(
            {
                "client": client_id.value,
                "display_name": spec.display_name,
                "mcp_root_key": spec.mcp_root_key,
                "global_mcp_config_path": str(global_mcp_path),
                "supports_project_mcp": spec.supports_project_mcp,
                "global_asset_root": str(global_asset_root) if global_asset_root is not None else None,
            }
        )

    print_result(result=ToolResult(success=True, data={"clients": entries}), as_json=as_json)


@mcp_app.command("snippet")
def mcp_snippet(
    ctx: typer.Context,
    client: ClientId = typer.Option(ClientId.ANTIGRAVITY, "--client", help="Target client schema."),
    path: Optional[Path] = typer.Option(None, "-p", "--path", help="Vault root directory."),
    server_name: str = typer.Option(DEFAULT_SERVER_NAME, "--server-name", help="Server key in client config."),
    launcher: LauncherMode = typer.Option(LauncherMode.AUTO, "--launcher", help="Launcher mode: auto, python, binary, or uvx."),
) -> None:
    """Print a ready-to-paste MCP client JSON snippet without writing to disk."""
    as_json = bool(ctx.obj.get("as_json", True))
    vault_root = _resolve_vault_root(ctx=ctx, path=path)

    try:
        request = McpConfigureRequest(
            client_id=client,
            scope=McpScope.GLOBAL,
            vault_root=vault_root,
            server_name=server_name,
            launcher=launcher,
        )
        server_cmd = resolve_server_command(vault_root=request.vault_root, launcher=request.launcher)
    except McpConfigurationError as exc:
        _fail_with_hint(message=exc.message, hint=exc.actionable_hint, as_json=as_json)

    spec = get_client_spec(client_id=client)
    entry = build_server_entry(client_spec=spec, server_command=server_cmd)
    snippet = {spec.mcp_root_key: {request.server_name: entry}}
    data = {
        "client": client.value,
        "launcher_used": server_cmd.launcher_used.value,
        "snippet": snippet,
    }
    print_result(
        result=ToolResult(success=True, data=data, warnings=list(server_cmd.warnings)),
        as_json=as_json,
    )


@mcp_app.command("configure")
def mcp_configure(
    ctx: typer.Context,
    client: ClientId = typer.Option(..., "--client", help="Target client: antigravity, claude-desktop, claude-code, cursor, vscode."),
    scope: McpScope = typer.Option(McpScope.GLOBAL, "--scope", help="Config scope: global or project."),
    path: Optional[Path] = typer.Option(None, "-p", "--path", help="Vault root directory."),
    server_name: str = typer.Option(DEFAULT_SERVER_NAME, "--server-name", help="Server key in client config."),
    launcher: LauncherMode = typer.Option(LauncherMode.AUTO, "--launcher", help="Launcher mode: auto, python, binary, or uvx."),
    config_path: Optional[Path] = typer.Option(None, "--config-path", help="Optional custom JSON config file path."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview merged config without writing to disk."),
    no_backup: bool = typer.Option(False, "--no-backup", help="Disable timestamped backup before modifying existing config."),
) -> None:
    """Safely merge Slipbox MCP server configuration into a client JSON file."""
    as_json = bool(ctx.obj.get("as_json", True))
    vault_root = _resolve_vault_root(ctx=ctx, path=path)
    backup_policy = BackupPolicy.DISABLED if no_backup else BackupPolicy.TIMESTAMPED

    try:
        request = McpConfigureRequest(
            client_id=client,
            scope=scope,
            vault_root=vault_root,
            server_name=server_name,
            launcher=launcher,
            config_path_override=config_path,
            backup_policy=backup_policy,
        )
        server_cmd = resolve_server_command(vault_root=request.vault_root, launcher=request.launcher)
        plan = plan_mcp_config_merge(request=request, server_command=server_cmd)
    except McpConfigurationError as exc:
        _fail_with_hint(message=exc.message, hint=exc.actionable_hint, as_json=as_json)

    if dry_run:
        dry_run_data: dict[str, object] = {
            "dry_run": True,
            "client": plan.client_id.value,
            "config_path": str(plan.config_path),
            "server_name": plan.server_name,
            "is_changed": plan.is_changed,
            "server_entry": plan.server_entry,
        }
        print_result(result=ToolResult(success=True, data=dry_run_data, warnings=list(plan.warnings)), as_json=as_json)
        return

    write_result = write_mcp_config(plan=plan, backup_policy=backup_policy)
    write_data: dict[str, object] = {
        "client": write_result.client_id.value,
        "config_path": str(write_result.config_path),
        "server_name": write_result.server_name,
        "is_changed": write_result.is_changed,
        "backup_path": write_result.backup_path,
    }
    kit_hint = _build_kit_sync_hint(vault_root=request.vault_root, server_name=write_result.server_name)
    print_result(
        result=ToolResult(success=True, data=write_data, warnings=list(write_result.warnings), actionable_hint=kit_hint),
        as_json=as_json,
    )


def _build_kit_sync_hint(vault_root: Path, server_name: str) -> str | None:
    if server_name == DEFAULT_SERVER_NAME:
        return None

    return f"To bind this vault's AGENTS.md to server '{server_name}', run: slipbox-cli kit install -p \"{vault_root}\" --server-name {server_name}"


def _resolve_vault_root(ctx: typer.Context, path: Path | None) -> Path:
    effective_path = path or ctx.obj.get("slipbox_path")
    if effective_path is not None:
        return Path(effective_path).resolve()

    return SlipboxConfig.from_env().vault_root


def _fail_with_hint(message: str, hint: str, as_json: bool) -> NoReturn:
    if as_json:
        print_result(
            result=ToolResult(success=False, error=message, actionable_hint=hint),
            as_json=True,
        )
        raise typer.Exit(code=1)

    print_error(f"{message} ({hint})")
    raise typer.Exit(code=1)
