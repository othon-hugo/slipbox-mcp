"""Note audit commands for the slipbox-cli (audit, audit-frontmatter, audit-backmatter, audit-refs)."""

from __future__ import annotations

from typing import Optional

import typer

from slipbox.application.queries.audit import (
    AuditBackmatterUseCase,
    AuditFileReferencesUseCase,
    AuditFrontmatterUseCase,
    AuditNoteUseCase,
)
from slipbox.interfaces.cli.context import CliContext, get_cli_context
from slipbox.interfaces.cli.output import print_error, print_result

note_app = typer.Typer(name="note", help="Note inspection and audit commands.", no_args_is_help=True)


def _get_ctx(ctx: typer.Context) -> tuple[CliContext, bool]:
    return get_cli_context(ctx=ctx), ctx.obj["as_json"]


@note_app.command("audit")
def note_audit(ctx: typer.Context, identifier: str = typer.Argument(..., help="Note ID, slug, or relative path.")) -> None:
    """Audit a note against permanent note policy rules."""
    cli_ctx, as_json = _get_ctx(ctx)
    result = AuditNoteUseCase(note_repository=cli_ctx.note_repository).execute(identifier=identifier)
    if not result.success:
        print_error(result.actionable_hint or "Audit failed.")
    print_result(result=result, as_json=as_json)


@note_app.command("audit-frontmatter")
def note_audit_frontmatter(ctx: typer.Context, identifier: str = typer.Argument(..., help="Note ID, slug, or relative path.")) -> None:
    """Audit frontmatter fields: title, abstract length, and tags."""
    cli_ctx, as_json = _get_ctx(ctx)
    result = AuditFrontmatterUseCase(note_repository=cli_ctx.note_repository).execute(identifier=identifier)
    if not result.success:
        print_error(result.actionable_hint or "Frontmatter audit failed.")
    print_result(result=result, as_json=as_json)


@note_app.command("audit-backmatter")
def note_audit_backmatter(ctx: typer.Context, identifier: str = typer.Argument(..., help="Note ID, slug, or relative path.")) -> None:
    """Audit links block and glossary block density."""
    cli_ctx, as_json = _get_ctx(ctx)
    result = AuditBackmatterUseCase(note_repository=cli_ctx.note_repository).execute(identifier=identifier)
    if not result.success:
        print_error(result.actionable_hint or "Backmatter audit failed.")
    print_result(result=result, as_json=as_json)


@note_app.command("audit-refs")
def note_audit_refs(
    ctx: typer.Context,
    folder: Optional[str] = typer.Option("all", "--folder", "-f", help="Folder scope: inbox, notes, archive, or all."),
) -> None:
    """Detect broken file references across the vault or a specific folder."""
    cli_ctx, as_json = _get_ctx(ctx)
    result = AuditFileReferencesUseCase(query_service=cli_ctx.query_service).execute(folder=folder or "all")
    print_result(result=result, as_json=as_json)
