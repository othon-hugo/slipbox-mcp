"""Root typer application for the slipbox-cli administrative interface."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

from slipbox.interfaces.cli_app.context import build_context

app = typer.Typer(
    name="slipbox-cli",
    help="Administrative CLI for the Slipbox Zettelkasten vault.",
    no_args_is_help=True,
)


@app.callback()
def root_callback(
    ctx: typer.Context,
    path: Optional[Path] = typer.Option(None, "-p", "--path", envvar="VAULT_PATH", metavar="VAULT_PATH", help="Path to the vault root directory."),
    as_json: bool = typer.Option(True, "--json/--no-json", help="Emit output as JSON (default) or plain text."),
) -> None:
    """Slipbox administrative CLI. Set VAULT_PATH env var or pass -p to every command."""
    ctx.ensure_object(dict)
    ctx.obj["context"] = build_context(path=path)
    ctx.obj["as_json"] = as_json


from slipbox.interfaces.cli_app.note_commands import note_app  # noqa: E402
from slipbox.interfaces.cli_app.vault_commands import vault_app  # noqa: E402

app.add_typer(vault_app)
app.add_typer(note_app)
