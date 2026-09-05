"""
Tests for note validation and linting capabilities.
"""

from pathlib import Path
from typing import Any

import pytest

from slipbox_mcp.config import SlipboxConfig
from slipbox_mcp.models import NoteFolder
from slipbox_mcp.server import create_server
from slipbox_mcp.validator import (
    lint_note_document,
    validate_filename_format,
    validate_markdown_syntax,
    validate_permanent_note_integrity,
    validate_timestamp_date_consistency,
)
from slipbox_mcp.vault import SlipboxVault


def test_validate_timestamp_date_consistency() -> None:
    # Matching timestamp and date (returns empty error list)
    assert validate_timestamp_date_consistency("20260530121554", "2026-05-30 12:15:54") == []
    assert validate_timestamp_date_consistency("20260530121554", "2026-05-30T12:15:54") == []

    # Mismatching timestamp and date (returns non-empty error list)
    assert len(validate_timestamp_date_consistency("20260530121554", "2026-05-30 12:15:55")) > 0
    assert len(validate_timestamp_date_consistency("20260530121554", "invalid-date")) > 0
    assert len(validate_timestamp_date_consistency("invalid_id", "2026-05-30 12:15:54")) > 0


def test_validate_filename_format() -> None:
    # Valid formats (returns empty error list)
    assert validate_filename_format("20260530121554.estado.md", "20260530121554") == []
    assert validate_filename_format("notes/20260530121554.direito-administrativo.md", "20260530121554") == []

    # Invalid formats (returns non-empty error list)
    assert len(validate_filename_format("estado.md", "20260530121554")) > 0
    assert len(validate_filename_format("20260530121554_estado.md", "20260530121554")) > 0
    assert len(validate_filename_format("20260530121554.Estado.md", "20260530121554")) > 0
    assert len(validate_filename_format("20260530121554.estado.txt", "20260530121554")) > 0
    assert len(validate_filename_format("20260530121555.estado.md", "20260530121554")) > 0


def test_validate_markdown_syntax() -> None:
    # Valid markdown with frontmatter and H1
    valid_content = "---\nid: '20260530121554'\ntitle: Heading\ndate: '2026-05-30 12:15:54'\nlanguage: pt\n---\n\n# Heading\n\nSome text with [[link]] and `code`."
    assert validate_markdown_syntax(valid_content) == []

    # Unclosed wikilink
    unclosed_link = valid_content + "\nUnclosed [[link."
    errors = validate_markdown_syntax(unclosed_link)
    assert any("Mismatched wikilink brackets" in e for e in errors)

    # Missing frontmatter delimiter
    no_fm = "# Heading\n\nNo frontmatter."
    errors = validate_markdown_syntax(no_fm)
    assert any("YAML frontmatter" in e for e in errors)

    # Unclosed block comment delimiter %%
    unclosed_block = valid_content + "\n%% link-block \ntext"
    errors = validate_markdown_syntax(unclosed_block)
    assert any("%%" in e for e in errors)


def test_validate_permanent_note_integrity_flags_missing_links_and_glossary(vault: SlipboxVault) -> None:
    orphan_note = vault.get_note("20260601090000")
    assert orphan_note is not None

    errors = validate_permanent_note_integrity(doc=orphan_note)
    assert any("at least 5 valid references" in e for e in errors)
    assert any("%% glossary-block %%" in e for e in errors)


def test_lint_note_document_aggregates_errors_and_warnings(vault: SlipboxVault) -> None:
    orphan_note = vault.get_note("20260601090000")
    assert orphan_note is not None

    report = lint_note_document(doc=orphan_note)
    assert report.id == "20260601090000"
    assert report.is_valid_for_promotion is False
    assert len(report.warnings) > 0


def test_vault_lint_note_tool(vault: SlipboxVault) -> None:
    # Lint specific note
    report = vault.lint_note(note_id_or_path="20260601090000")
    assert isinstance(report, dict)
    assert report["id"] == "20260601090000"
    assert "is_valid_for_promotion" in report

    # Lint all inbox notes
    batch = vault.lint_note(all_notes=True, folder=NoteFolder.INBOX)
    assert isinstance(batch, dict)
    assert batch["total_checked"] >= 2
    assert "reports" in batch


@pytest.mark.asyncio
async def test_mcp_lint_note_tool_execution(temp_vault_dir: Path) -> None:
    config = SlipboxConfig(root_path=temp_vault_dir)
    server = create_server(config=config)

    result: Any = await server.call_tool(
        name="lint_note",
        arguments={"identifier": "20260601090000"},
    )
    assert len(result.content) > 0
    text = result.content[0].text
    assert "20260601090000" in text
    assert "is_valid_for_promotion" in text
