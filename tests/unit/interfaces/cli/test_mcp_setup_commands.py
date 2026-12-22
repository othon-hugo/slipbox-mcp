"""Unit tests for slipbox-cli mcp subcommands (clients, snippet, configure)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from slipbox.interfaces.cli.app import app

runner = CliRunner()


def test_mcp_clients_lists_all_five_clients_without_touching_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    monkeypatch.chdir(tmp_path)

    # Act
    result = runner.invoke(app, ["mcp", "clients"])

    # Assert
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    client_names = {entry["client"] for entry in parsed["data"]["clients"]}
    assert client_names == {"antigravity", "claude-desktop", "claude-code", "cursor", "vscode"}
    assert not (tmp_path / "inbox").exists()
    assert not (tmp_path / ".slipbox.db").exists()


def test_mcp_snippet_outputs_vscode_servers_schema(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "my-vault"

    # Act
    result = runner.invoke(
        app,
        ["mcp", "snippet", "--client", "vscode", "-p", str(vault_dir), "--launcher", "python"],
    )

    # Assert
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    snippet = parsed["data"]["snippet"]
    assert "servers" in snippet
    assert snippet["servers"]["slipbox"]["type"] == "stdio"
    assert snippet["servers"]["slipbox"]["args"][-1] == str(vault_dir.resolve())


def test_mcp_configure_merges_and_preserves_existing_servers(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "vault"
    config_file = tmp_path / "mcp_config.json"
    config_file.write_text(
        json.dumps({"mcpServers": {"existing": {"command": "/bin/echo", "args": ["ok"]}}}),
        encoding="utf-8",
    )

    # Act
    result = runner.invoke(
        app,
        [
            "mcp",
            "configure",
            "--client",
            "antigravity",
            "-p",
            str(vault_dir),
            "--config-path",
            str(config_file),
            "--launcher",
            "python",
        ],
    )

    # Assert
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["data"]["is_changed"] is True
    assert parsed["data"]["backup_path"] is not None
    merged = json.loads(config_file.read_text(encoding="utf-8"))
    assert "existing" in merged["mcpServers"]
    assert "slipbox" in merged["mcpServers"]


def test_mcp_configure_fails_closed_on_corrupted_json(tmp_path: Path) -> None:
    # Arrange
    config_file = tmp_path / "broken.json"
    config_file.write_text("{not-valid-json", encoding="utf-8")

    # Act
    result = runner.invoke(
        app,
        [
            "mcp",
            "configure",
            "--client",
            "cursor",
            "-p",
            str(tmp_path / "vault"),
            "--config-path",
            str(config_file),
            "--launcher",
            "python",
        ],
    )

    # Assert
    assert result.exit_code == 1
    parsed = json.loads(result.output)
    assert parsed["success"] is False
    assert "not valid JSON" in parsed["error"]
    assert config_file.read_text(encoding="utf-8") == "{not-valid-json"


def test_mcp_configure_with_custom_server_name_emits_kit_sync_hint(tmp_path: Path) -> None:
    # Arrange
    vault_dir = tmp_path / "law-vault"
    config_file = tmp_path / "mcp_config.json"

    # Act
    result = runner.invoke(
        app,
        [
            "mcp",
            "configure",
            "--client",
            "antigravity",
            "-p",
            str(vault_dir),
            "--server-name",
            "slipbox-law",
            "--config-path",
            str(config_file),
            "--launcher",
            "python",
        ],
    )

    # Assert
    assert result.exit_code == 0
    parsed = json.loads(result.output)
    assert parsed["actionable_hint"] is not None
    assert "--server-name slipbox-law" in parsed["actionable_hint"]
