"""Tests for slipbox-cli note subcommands (audit, audit-frontmatter, audit-backmatter, audit-refs)."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from typer.testing import CliRunner

from slipbox.application.dtos import ToolResult
from slipbox.interfaces.cli.app import app

runner = CliRunner()


def _mock_ctx() -> MagicMock:
    ctx = MagicMock()
    ctx.note_repository = MagicMock()
    ctx.query_service = MagicMock()
    ctx.config = MagicMock()
    return ctx


def test_note_audit_returns_json(tmp_path: Path) -> None:
    expected = ToolResult(success=True, data={"id": "20260908120000", "is_satisfied": False, "violations": [], "warnings": []})
    with patch("slipbox.interfaces.cli.context.build_context", return_value=_mock_ctx()):
        with patch("slipbox.interfaces.cli.commands.note.AuditNoteUseCase") as mock_uc:
            mock_uc.return_value.execute.return_value = expected
            result = runner.invoke(app, ["-p", str(tmp_path), "note", "audit", "20260908120000"])
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["success"] is True
    assert parsed["data"]["id"] == "20260908120000"


def test_note_audit_frontmatter_returns_json(tmp_path: Path) -> None:
    expected = ToolResult(success=True, data={"id": "20260908120000", "issues": []})
    with patch("slipbox.interfaces.cli.context.build_context", return_value=_mock_ctx()):
        with patch("slipbox.interfaces.cli.commands.note.AuditFrontmatterUseCase") as mock_uc:
            mock_uc.return_value.execute.return_value = expected
            result = runner.invoke(app, ["-p", str(tmp_path), "note", "audit-frontmatter", "20260908120000"])
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["success"] is True


def test_note_audit_backmatter_returns_json(tmp_path: Path) -> None:
    expected = ToolResult(success=True, data={"id": "20260908120000", "issues": []})
    with patch("slipbox.interfaces.cli.context.build_context", return_value=_mock_ctx()):
        with patch("slipbox.interfaces.cli.commands.note.AuditBackmatterUseCase") as mock_uc:
            mock_uc.return_value.execute.return_value = expected
            result = runner.invoke(app, ["-p", str(tmp_path), "note", "audit-backmatter", "20260908120000"])
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["success"] is True


def test_note_audit_refs_returns_json(tmp_path: Path) -> None:
    expected = ToolResult(success=True, data={"broken_references": [], "broken_references_count": 0})
    with patch("slipbox.interfaces.cli.context.build_context", return_value=_mock_ctx()):
        with patch("slipbox.interfaces.cli.commands.note.AuditFileReferencesUseCase") as mock_uc:
            mock_uc.return_value.execute.return_value = expected
            result = runner.invoke(app, ["-p", str(tmp_path), "note", "audit-refs"])
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["success"] is True
    assert parsed["data"]["broken_references_count"] == 0
