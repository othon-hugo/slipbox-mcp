"""Vault administrative commands for the slipbox-cli (sync, health, taxonomy, normalize)."""

from __future__ import annotations

import typer

from slipbox.application.dtos import ToolResult
from slipbox.application.services.normalization import NormalizeVaultFilenamesUseCase
from slipbox.application.services.sync import sync_database
from slipbox.interfaces.cli.context import CliContext, get_cli_context
from slipbox.interfaces.cli.output import print_error, print_result

vault_app = typer.Typer(name="vault", help="Vault-level administrative commands.", no_args_is_help=True)


def _get_ctx(ctx: typer.Context) -> tuple[CliContext, bool]:
    return get_cli_context(ctx=ctx), ctx.obj["as_json"]


@vault_app.command("sync")
def vault_sync(ctx: typer.Context) -> None:
    """Rebuild the SQLite read model by scanning all vault notes and canvases."""
    cli_ctx, as_json = _get_ctx(ctx)
    notes, canvases = sync_database(config=cli_ctx.config)
    result: ToolResult = ToolResult(success=True, data={"indexed_notes": notes, "indexed_canvases": canvases})
    print_result(result=result, as_json=as_json)


@vault_app.command("health")
def vault_health(ctx: typer.Context) -> None:
    """Display aggregate health metrics for the vault."""
    cli_ctx, as_json = _get_ctx(ctx)
    data = cli_ctx.query_service.inspect_vault_health()
    result: ToolResult = ToolResult(success=True, data=data)
    print_result(result=result, as_json=as_json)


@vault_app.command("taxonomy")
def vault_taxonomy(ctx: typer.Context) -> None:
    """List all vault tags ordered by frequency."""
    cli_ctx, as_json = _get_ctx(ctx)
    data = cli_ctx.query_service.inspect_vault_taxonomy()
    result: ToolResult = ToolResult(success=True, data=data)
    print_result(result=result, as_json=as_json)


@vault_app.command("normalize")
def vault_normalize(ctx: typer.Context) -> None:
    """Normalize non-conforming note filenames and update all wikilink references."""
    cli_ctx, as_json = _get_ctx(ctx)
    use_case = NormalizeVaultFilenamesUseCase(config=cli_ctx.config)
    result = use_case.execute()
    if not result.success:
        print_error(result.error or "Normalization failed.")
    notes_synced, canvases_synced = sync_database(config=cli_ctx.config)
    data = {**(result.data or {}), "indexed_notes": notes_synced, "indexed_canvases": canvases_synced}
    print_result(result=ToolResult(success=True, data=data), as_json=as_json)
