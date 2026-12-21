"""Formatting helpers for slipbox-cli stdout and stderr output."""

from __future__ import annotations

import json

import typer

from slipbox.application.dtos import ToolResult


def print_result(result: ToolResult, as_json: bool) -> None:
    """Prints ToolResult to stdout as JSON or as plain text."""
    if as_json:
        typer.echo(json.dumps(result.model_dump(), indent=2))
    else:
        _print_plain(result=result)


def print_error(message: str) -> None:
    """Prints an error message to stderr and exits with code 1."""
    typer.echo(message, err=True)
    raise typer.Exit(code=1)


def _print_plain(result: ToolResult) -> None:
    status = "success" if result.success else "error"
    hint = f" ({result.actionable_hint})" if result.actionable_hint else ""
    typer.echo(f"{status}{hint}")
