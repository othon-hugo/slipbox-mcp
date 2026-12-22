"""Unit tests for slipbox-cli kit subcommands (list, status, install)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from slipbox.interfaces.cli.app import app

runner = CliRunner()


def test_kit_list_does_not_create_vault_structure_in_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    monkeypatch.chdir(tmp_path)

    # Act
    result = runner.invoke(app, ["kit", "list"])

    # Assert
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["success"] is True
    assert parsed["data"]["count"] == 13
    assert not (tmp_path / "inbox").exists()
    assert not (tmp_path / ".slipbox.db").exists()


def test_kit_install_dry_run_writes_nothing_to_disk(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "vault"

    # Act
    dry_run = runner.invoke(app, ["kit", "install", "-p", str(vault_dir), "--dry-run"])

    # Assert
    assert dry_run.exit_code == 0
    parsed = json.loads(dry_run.output)
    assert parsed["data"]["dry_run"] is True
    assert parsed["data"]["has_mutations"] is True
    assert not (vault_dir / "AGENTS.md").exists()


def test_kit_install_and_status_report_all_assets_up_to_date(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "vault"

    # Act
    applied = runner.invoke(app, ["kit", "install", "-p", str(vault_dir)])
    status = runner.invoke(app, ["kit", "status", "-p", str(vault_dir)])

    # Assert
    assert applied.exit_code == 0
    assert len(json.loads(applied.output)["data"]["created"]) == 13
    assert (vault_dir / "AGENTS.md").exists()
    assert (vault_dir / ".agents" / ".slipbox-manifest.json").exists()

    assert status.exit_code == 0
    status_data = json.loads(status.output)["data"]
    assert status_data["manifest_present"] is True
    assert len(status_data["up_to_date"]) == 13
    assert status_data["missing"] == []


def test_kit_install_global_claude_desktop_reports_native_mcp_support(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    monkeypatch.chdir(tmp_path)

    # Act
    result = runner.invoke(app, ["kit", "install", "--scope", "global", "--client", "claude-desktop"])

    # Assert
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["success"] is True
    assert parsed["data"]["disk_assets_supported"] is False
    assert "MCP protocol" in parsed["actionable_hint"]
    assert not (tmp_path / "inbox").exists()


def test_kit_install_with_custom_server_name_and_domain_renders_and_preserves_status(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "custom-vault"

    # Act
    installed = runner.invoke(
        app,
        [
            "kit",
            "install",
            "-p",
            str(vault_dir),
            "--server-name",
            "slipbox-law",
            "--domain",
            "Direito Constitucional",
        ],
    )
    status = runner.invoke(app, ["kit", "status", "-p", str(vault_dir)])

    # Assert
    assert installed.exit_code == 0
    agents_text = (vault_dir / "AGENTS.md").read_text(encoding="utf-8")
    assert "`slipbox-law`" in agents_text
    assert "Direito Constitucional" in agents_text

    assert status.exit_code == 0
    status_data = json.loads(status.output)["data"]
    assert len(status_data["up_to_date"]) == 13
    assert status_data["outdated"] == []
    assert status_data["render_context"] == {
        "server_name": "slipbox-law",
        "vault_domain": "Direito Constitucional",
    }


def test_kit_install_rejects_server_name_for_global_scope(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    monkeypatch.chdir(tmp_path)

    # Act
    result = runner.invoke(
        app,
        [
            "kit",
            "install",
            "--scope",
            "global",
            "--client",
            "cursor",
            "--server-name",
            "slipbox-work",
        ],
    )

    # Assert
    assert result.exit_code == 1
    parsed = json.loads(result.output)
    assert parsed["success"] is False
    assert "vault" in parsed["error"].lower()
