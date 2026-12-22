"""Unit tests for shell-independent MCP command resolution and JSON merging."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from slipbox.application.services.mcp_config import (
    BackupPolicy,
    LauncherMode,
    McpConfigurationError,
    McpConfigureRequest,
    plan_mcp_config_merge,
    resolve_server_command,
    write_mcp_config,
)
from slipbox.infrastructure.clients.registry import ClientId, McpScope


def test_resolve_server_command_auto_preserves_venv_symlink_path(tmp_path: Path) -> None:
    # Arrange
    venv_python = tmp_path / ".venv" / "bin" / "python"
    vault_dir = tmp_path / "vault"

    # Act
    resolved = resolve_server_command(
        vault_root=vault_dir,
        launcher=LauncherMode.AUTO,
        executable=str(venv_python),
    )

    # Assert
    assert resolved.launcher_used == LauncherMode.PYTHON
    assert resolved.command == str(venv_python)
    assert resolved.args == ("-m", "slipbox", "--path", str(vault_dir.resolve()))
    assert resolved.warnings == ()


def test_resolve_server_command_auto_switches_to_uvx_when_ephemeral_cache_detected(tmp_path: Path) -> None:
    # Arrange
    ephemeral_python = "/home/user/.cache/uv/cache/archive-v0/abc123/bin/python"
    vault_dir = tmp_path / "vault"

    # Act
    resolved = resolve_server_command(
        vault_root=vault_dir,
        launcher=LauncherMode.AUTO,
        executable=ephemeral_python,
        which_lookup=lambda name: "/usr/local/bin/uvx" if name == "uvx" else None,
    )

    # Assert
    assert resolved.launcher_used == LauncherMode.UVX
    assert resolved.command == "/usr/local/bin/uvx"
    assert resolved.args == ("--from", "slipbox-mcp-server", "slipbox-mcp", "--path", str(vault_dir.resolve()))
    assert len(resolved.warnings) == 1


def test_resolve_server_command_binary_fails_when_missing_beside_python(tmp_path: Path) -> None:
    # Arrange
    venv_python = tmp_path / ".venv" / "bin" / "python"
    venv_python.parent.mkdir(parents=True)
    venv_python.write_text("", encoding="utf-8")

    # Act & Assert
    with pytest.raises(McpConfigurationError) as exc_info:
        resolve_server_command(
            vault_root=tmp_path / "vault",
            launcher=LauncherMode.BINARY,
            executable=str(venv_python),
            which_lookup=lambda _: "/usr/local/bin/slipbox-mcp",
        )

    assert exc_info.value.operation == "resolve_binary_launcher"


def test_mcp_configure_request_rejects_invalid_server_name(tmp_path: Path) -> None:
    # Arrange & Act & Assert
    with pytest.raises(McpConfigurationError) as exc_info:
        McpConfigureRequest(
            client_id=ClientId.ANTIGRAVITY,
            scope=McpScope.GLOBAL,
            vault_root=tmp_path,
            server_name="invalid server name!",
        )

    assert exc_info.value.operation == "validate_server_name"


def test_plan_and_write_preserves_existing_keys_and_servers_in_claude_code(tmp_path: Path) -> None:
    # Arrange
    home = tmp_path / "home"
    claude_json = home / ".claude.json"
    claude_json.parent.mkdir(parents=True)
    claude_json.write_text(
        json.dumps(
            {
                "numStartups": 42,
                "mcpServers": {
                    "other-server": {"command": "/usr/bin/node", "args": ["index.js"]},
                },
            }
        ),
        encoding="utf-8",
    )
    vault_dir = tmp_path / "vault"
    server_cmd = resolve_server_command(
        vault_root=vault_dir,
        launcher=LauncherMode.PYTHON,
        executable="/opt/venv/bin/python",
    )
    request = McpConfigureRequest(
        client_id=ClientId.CLAUDE_CODE,
        scope=McpScope.GLOBAL,
        vault_root=vault_dir,
        server_name="slipbox-work",
    )
    fixed_ts = datetime(2026, 12, 22, 15, 0, 0, tzinfo=timezone.utc)

    # Act
    plan = plan_mcp_config_merge(request=request, server_command=server_cmd, home_dir=home)
    write_result = write_mcp_config(plan=plan, backup_policy=BackupPolicy.TIMESTAMPED, timestamp=fixed_ts)
    second_plan = plan_mcp_config_merge(request=request, server_command=server_cmd, home_dir=home)

    # Assert
    assert write_result.is_changed is True
    assert write_result.backup_path == str(home / ".claude.json.bak.20261222T150000Z")
    persisted = json.loads(claude_json.read_text(encoding="utf-8"))
    assert persisted["numStartups"] == 42
    assert "other-server" in persisted["mcpServers"]
    assert persisted["mcpServers"]["slipbox-work"] == {
        "type": "stdio",
        "command": "/opt/venv/bin/python",
        "args": ["-m", "slipbox", "--path", str(vault_dir.resolve())],
    }
    assert second_plan.is_changed is False


def test_plan_uses_servers_root_key_for_vscode(tmp_path: Path) -> None:
    # Arrange
    home = tmp_path / "home"
    vault_dir = tmp_path / "vault"
    server_cmd = resolve_server_command(
        vault_root=vault_dir,
        launcher=LauncherMode.PYTHON,
        executable="/opt/venv/bin/python",
    )
    request = McpConfigureRequest(
        client_id=ClientId.VSCODE,
        scope=McpScope.GLOBAL,
        vault_root=vault_dir,
    )

    # Act
    plan = plan_mcp_config_merge(
        request=request,
        server_command=server_cmd,
        platform_name="linux",
        home_dir=home,
    )

    # Assert
    assert plan.root_key == "servers"
    assert "servers" in plan.merged_document
    assert "mcpServers" not in plan.merged_document
    assert plan.server_entry["type"] == "stdio"


def test_plan_fails_closed_on_corrupted_json_without_modifying_file(tmp_path: Path) -> None:
    # Arrange
    home = tmp_path / "home"
    config_path = home / ".cursor" / "mcp.json"
    config_path.parent.mkdir(parents=True)
    raw_corrupt = "{ broken json"
    config_path.write_text(raw_corrupt, encoding="utf-8")
    server_cmd = resolve_server_command(
        vault_root=tmp_path / "vault",
        launcher=LauncherMode.PYTHON,
        executable="/opt/venv/bin/python",
    )
    request = McpConfigureRequest(
        client_id=ClientId.CURSOR,
        scope=McpScope.GLOBAL,
        vault_root=tmp_path / "vault",
    )

    # Act & Assert
    with pytest.raises(McpConfigurationError) as exc_info:
        plan_mcp_config_merge(request=request, server_command=server_cmd, home_dir=home)

    assert exc_info.value.operation == "read_client_config"
    assert config_path.read_text(encoding="utf-8") == raw_corrupt
