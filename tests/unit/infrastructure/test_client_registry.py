"""Unit tests for the multi-platform MCP client registry."""

from __future__ import annotations

from pathlib import Path

import pytest

from slipbox.infrastructure.assets.loader import AssetCategory
from slipbox.infrastructure.clients.registry import (
    CLIENT_SPECS,
    ClientId,
    McpScope,
    get_client_spec,
    resolve_global_asset_root,
    resolve_mcp_config_path,
)


def test_client_specs_is_immutable_and_covers_all_five_clients() -> None:
    # Arrange & Act
    client_ids = set(CLIENT_SPECS.keys())

    # Assert
    assert client_ids == {
        ClientId.ANTIGRAVITY,
        ClientId.CLAUDE_DESKTOP,
        ClientId.CLAUDE_CODE,
        ClientId.CURSOR,
        ClientId.VSCODE,
    }
    with pytest.raises(TypeError):
        CLIENT_SPECS[ClientId.ANTIGRAVITY] = get_client_spec(client_id=ClientId.CURSOR)  # type: ignore[index]


@pytest.mark.parametrize(
    ("client_id", "platform_name", "expected_suffix"),
    [
        (ClientId.ANTIGRAVITY, "linux", ".gemini/config/mcp_config.json"),
        (ClientId.CLAUDE_CODE, "linux", ".claude.json"),
        (ClientId.CURSOR, "darwin", ".cursor/mcp.json"),
        (ClientId.CLAUDE_DESKTOP, "linux", ".config/Claude/claude_desktop_config.json"),
        (ClientId.CLAUDE_DESKTOP, "darwin", "Library/Application Support/Claude/claude_desktop_config.json"),
        (ClientId.VSCODE, "linux", ".config/Code/User/mcp.json"),
        (ClientId.VSCODE, "darwin", "Library/Application Support/Code/User/mcp.json"),
    ],
)
def test_resolve_mcp_config_path_global_unix(
    tmp_path: Path,
    client_id: ClientId,
    platform_name: str,
    expected_suffix: str,
) -> None:
    # Arrange
    home = tmp_path / "home"

    # Act
    resolved = resolve_mcp_config_path(
        client_id=client_id,
        scope=McpScope.GLOBAL,
        platform_name=platform_name,
        home_dir=home,
    )

    # Assert
    assert resolved == home / expected_suffix


def test_resolve_mcp_config_path_global_windows_uses_appdata(tmp_path: Path) -> None:
    # Arrange
    home = tmp_path / "home"
    appdata = tmp_path / "AppData" / "Roaming"

    # Act
    claude_path = resolve_mcp_config_path(
        client_id=ClientId.CLAUDE_DESKTOP,
        scope=McpScope.GLOBAL,
        platform_name="win32",
        home_dir=home,
        appdata_dir=appdata,
    )
    vscode_path = resolve_mcp_config_path(
        client_id=ClientId.VSCODE,
        scope=McpScope.GLOBAL,
        platform_name="win32",
        home_dir=home,
        appdata_dir=appdata,
    )

    # Assert
    assert claude_path == appdata / "Claude" / "claude_desktop_config.json"
    assert vscode_path == appdata / "Code" / "User" / "mcp.json"


def test_resolve_mcp_config_path_windows_without_appdata_raises(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    monkeypatch.delenv("APPDATA", raising=False)

    # Act & Assert
    with pytest.raises(ValueError, match="APPDATA"):
        resolve_mcp_config_path(
            client_id=ClientId.CLAUDE_DESKTOP,
            scope=McpScope.GLOBAL,
            platform_name="win32",
            home_dir=tmp_path / "home",
        )


def test_resolve_mcp_config_path_project_scope_rejects_unsupported_clients(tmp_path: Path) -> None:
    # Arrange & Act & Assert
    with pytest.raises(ValueError, match="does not support project-scoped MCP config"):
        resolve_mcp_config_path(
            client_id=ClientId.CLAUDE_DESKTOP,
            scope=McpScope.PROJECT,
            vault_root=tmp_path,
        )


def test_resolve_global_asset_root_matches_client_capabilities(tmp_path: Path) -> None:
    # Arrange
    home = tmp_path / "home"

    # Act & Assert
    assert resolve_global_asset_root(client_id=ClientId.ANTIGRAVITY, home_dir=home) == home / ".gemini" / "config"
    assert resolve_global_asset_root(client_id=ClientId.CLAUDE_DESKTOP, home_dir=home) is None
    assert resolve_global_asset_root(client_id=ClientId.CLAUDE_CODE, home_dir=home) == home / ".claude"
    assert resolve_global_asset_root(client_id=ClientId.CURSOR, home_dir=home) == home / ".cursor"
    assert resolve_global_asset_root(client_id=ClientId.VSCODE, home_dir=home) == home / ".copilot"
    assert get_client_spec(client_id=ClientId.VSCODE).mcp_root_key == "servers"
    assert AssetCategory.RULE not in get_client_spec(client_id=ClientId.ANTIGRAVITY).global_asset_categories
    assert AssetCategory.RULE in get_client_spec(client_id=ClientId.ANTIGRAVITY).optional_global_categories
