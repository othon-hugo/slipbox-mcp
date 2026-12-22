"""Tests for slipbox-cli vault subcommands (sync, health, taxonomy, normalize)."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from typer.testing import CliRunner

from slipbox.application.dtos import ToolResult
from slipbox.interfaces.cli.app import app

runner = CliRunner()


def _mock_ctx(query_service: MagicMock | None = None) -> MagicMock:
    ctx = MagicMock()
    ctx.query_service = query_service or MagicMock()
    ctx.config = MagicMock()
    ctx.note_repository = MagicMock()
    return ctx


def test_vault_health_returns_json(tmp_path: Path) -> None:
    mock_qs = MagicMock()
    mock_qs.inspect_vault_health.return_value = {"total_notes": 10}
    cli_ctx = _mock_ctx(query_service=mock_qs)
    with patch("slipbox.interfaces.cli.context.build_context", return_value=cli_ctx):
        result = runner.invoke(app, ["-p", str(tmp_path), "vault", "health"])
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["success"] is True
    assert parsed["data"]["total_notes"] == 10


def test_vault_taxonomy_returns_json(tmp_path: Path) -> None:
    mock_qs = MagicMock()
    mock_qs.inspect_vault_taxonomy.return_value = [{"tag": "math", "count": 3}]
    cli_ctx = _mock_ctx(query_service=mock_qs)
    with patch("slipbox.interfaces.cli.context.build_context", return_value=cli_ctx):
        result = runner.invoke(app, ["-p", str(tmp_path), "vault", "taxonomy"])
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["success"] is True
    assert parsed["data"][0]["tag"] == "math"


def test_vault_sync_returns_json(tmp_path: Path) -> None:
    cli_ctx = _mock_ctx()
    with patch("slipbox.interfaces.cli.context.build_context", return_value=cli_ctx):
        with patch("slipbox.interfaces.cli.commands.vault.sync_database", return_value=(5, 2)):
            result = runner.invoke(app, ["-p", str(tmp_path), "vault", "sync"])
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["data"]["indexed_notes"] == 5
    assert parsed["data"]["indexed_canvases"] == 2


def test_vault_normalize_returns_json(tmp_path: Path) -> None:
    normalize_result = ToolResult(success=True, data={"renamed_count": 3, "notes_updated_count": 7, "canvases_updated_count": 1})
    cli_ctx = _mock_ctx()
    with patch("slipbox.interfaces.cli.context.build_context", return_value=cli_ctx):
        with patch("slipbox.interfaces.cli.commands.vault.NormalizeVaultFilenamesUseCase") as mock_uc:
            mock_uc.return_value.execute.return_value = normalize_result
            with patch("slipbox.interfaces.cli.commands.vault.sync_database", return_value=(20, 2)):
                result = runner.invoke(app, ["-p", str(tmp_path), "vault", "normalize"])
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["success"] is True
    assert parsed["data"]["renamed_count"] == 3
