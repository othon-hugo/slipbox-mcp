"""Root typer application for the slipbox-cli administrative interface."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

from slipbox.infrastructure.config import CANONICAL_VAULT_ENV_VAR

app = typer.Typer(
    name="slipbox-cli",
    help="Administrative CLI for the Slipbox Zettelkasten vault.",
    no_args_is_help=True,
)


@app.callback()
def root_callback(
    ctx: typer.Context,
    path: Optional[Path] = typer.Option(
        None,
        "-p",
        "--path",
        envvar=[CANONICAL_VAULT_ENV_VAR],
        metavar="SLIPBOX_PATH",
        help="Path to the vault root directory (default: SLIPBOX_PATH env var or cwd).",
    ),
    as_json: bool = typer.Option(True, "--json/--no-json", help="Emit output as JSON (default) or plain text."),
) -> None:
    """Slipbox administrative CLI. Set SLIPBOX_PATH or pass -p for vault commands."""
    ctx.ensure_object(dict)
    ctx.obj["slipbox_path"] = path
    ctx.obj["as_json"] = as_json


from slipbox.interfaces.cli.commands.kit import kit_app  # noqa: E402
from slipbox.interfaces.cli.commands.mcp_setup import mcp_app  # noqa: E402
from slipbox.interfaces.cli.commands.note import note_app  # noqa: E402
from slipbox.interfaces.cli.commands.vault import vault_app  # noqa: E402

app.add_typer(vault_app)
app.add_typer(note_app)
app.add_typer(kit_app)
app.add_typer(mcp_app)
