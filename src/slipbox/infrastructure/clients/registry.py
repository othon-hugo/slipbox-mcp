"""Declarative, deeply immutable registry for supported MCP clients and IDEs."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Final, Literal, Mapping

from slipbox.infrastructure.assets.loader import AssetCategory

McpRootKey = Literal["mcpServers", "servers"]

PLATFORM_DARWIN: Final[str] = "darwin"
PLATFORM_WIN32: Final[str] = "win32"

__all__ = [
    "CLIENT_SPECS",
    "ClientId",
    "ClientSpec",
    "McpRootKey",
    "McpScope",
    "get_client_spec",
    "resolve_global_asset_root",
    "resolve_mcp_config_path",
]


class ClientId(StrEnum):
    """Supported AI clients and IDEs."""

    ANTIGRAVITY = "antigravity"
    CLAUDE_DESKTOP = "claude-desktop"
    CLAUDE_CODE = "claude-code"
    CURSOR = "cursor"
    VSCODE = "vscode"


class McpScope(StrEnum):
    """Target scope for MCP server registration."""

    GLOBAL = "global"
    PROJECT = "project"


@dataclass(frozen=True)
class ClientSpec:
    """Immutable specification of a client's MCP schema and global asset capabilities."""

    client_id: ClientId
    display_name: str
    mcp_root_key: McpRootKey
    include_stdio_type: bool
    supports_project_mcp: bool
    global_asset_categories: tuple[AssetCategory, ...]
    optional_global_categories: tuple[AssetCategory, ...]


CLIENT_SPECS: Final[Mapping[ClientId, ClientSpec]] = MappingProxyType(
    {
        ClientId.ANTIGRAVITY: ClientSpec(
            client_id=ClientId.ANTIGRAVITY,
            display_name="Antigravity",
            mcp_root_key="mcpServers",
            include_stdio_type=False,
            supports_project_mcp=False,
            global_asset_categories=(AssetCategory.SKILL, AssetCategory.AGENT, AssetCategory.WORKFLOW),
            optional_global_categories=(AssetCategory.RULE,),
        ),
        ClientId.CLAUDE_DESKTOP: ClientSpec(
            client_id=ClientId.CLAUDE_DESKTOP,
            display_name="Claude Desktop",
            mcp_root_key="mcpServers",
            include_stdio_type=False,
            supports_project_mcp=False,
            global_asset_categories=(),
            optional_global_categories=(),
        ),
        ClientId.CLAUDE_CODE: ClientSpec(
            client_id=ClientId.CLAUDE_CODE,
            display_name="Claude Code",
            mcp_root_key="mcpServers",
            include_stdio_type=True,
            supports_project_mcp=True,
            global_asset_categories=(AssetCategory.SKILL, AssetCategory.AGENT, AssetCategory.WORKFLOW),
            optional_global_categories=(AssetCategory.RULE,),
        ),
        ClientId.CURSOR: ClientSpec(
            client_id=ClientId.CURSOR,
            display_name="Cursor",
            mcp_root_key="mcpServers",
            include_stdio_type=False,
            supports_project_mcp=True,
            global_asset_categories=(AssetCategory.SKILL,),
            optional_global_categories=(AssetCategory.RULE,),
        ),
        ClientId.VSCODE: ClientSpec(
            client_id=ClientId.VSCODE,
            display_name="VS Code / GitHub Copilot",
            mcp_root_key="servers",
            include_stdio_type=True,
            supports_project_mcp=True,
            global_asset_categories=(AssetCategory.SKILL,),
            optional_global_categories=(),
        ),
    }
)


def get_client_spec(client_id: ClientId) -> ClientSpec:
    """Returns the immutable ClientSpec for a supported ClientId."""
    return CLIENT_SPECS[client_id]


def resolve_mcp_config_path(
    client_id: ClientId,
    scope: McpScope,
    vault_root: Path | None = None,
    platform_name: str | None = None,
    home_dir: Path | None = None,
    appdata_dir: Path | None = None,
) -> Path:
    """Resolves the target MCP JSON configuration file path for a client and scope."""
    if scope == McpScope.PROJECT:
        return _resolve_project_mcp_path(client_id=client_id, vault_root=vault_root)

    effective_platform = platform_name or sys.platform
    effective_home = home_dir or Path.home()
    effective_appdata = _resolve_appdata_dir(appdata_dir=appdata_dir, home_dir=effective_home)

    return _resolve_global_mcp_path(
        client_id=client_id,
        platform_name=effective_platform,
        home_dir=effective_home,
        appdata_dir=effective_appdata,
    )


def resolve_global_asset_root(
    client_id: ClientId,
    home_dir: Path | None = None,
) -> Path | None:
    """Resolves the global filesystem directory for agent assets, or None if unsupported."""
    effective_home = home_dir or Path.home()
    mapping: dict[ClientId, Path | None] = {
        ClientId.ANTIGRAVITY: effective_home / ".gemini" / "config",
        ClientId.CLAUDE_DESKTOP: None,
        ClientId.CLAUDE_CODE: effective_home / ".claude",
        ClientId.CURSOR: effective_home / ".cursor",
        ClientId.VSCODE: effective_home / ".copilot",
    }

    return mapping[client_id]


def _resolve_project_mcp_path(client_id: ClientId, vault_root: Path | None) -> Path:
    spec = get_client_spec(client_id=client_id)

    if not spec.supports_project_mcp:
        raise ValueError(f"Client '{client_id.value}' does not support project-scoped MCP config; use global scope.")

    if vault_root is None:
        raise ValueError("Project-scoped MCP config resolution requires a non-None vault_root.")

    project_paths: dict[ClientId, Path] = {
        ClientId.CLAUDE_CODE: vault_root / ".mcp.json",
        ClientId.CURSOR: vault_root / ".cursor" / "mcp.json",
        ClientId.VSCODE: vault_root / ".vscode" / "mcp.json",
    }

    return project_paths[client_id]


def _resolve_global_mcp_path(
    client_id: ClientId,
    platform_name: str,
    home_dir: Path,
    appdata_dir: Path,
) -> Path:
    if client_id == ClientId.ANTIGRAVITY:
        return home_dir / ".gemini" / "config" / "mcp_config.json"

    if client_id == ClientId.CLAUDE_CODE:
        return home_dir / ".claude.json"

    if client_id == ClientId.CURSOR:
        return home_dir / ".cursor" / "mcp.json"

    if client_id == ClientId.CLAUDE_DESKTOP:
        return _resolve_platform_app_config(
            app_subpath=("Claude", "claude_desktop_config.json"),
            platform_name=platform_name,
            home_dir=home_dir,
            appdata_dir=appdata_dir,
        )

    return _resolve_platform_app_config(
        app_subpath=("Code", "User", "mcp.json"),
        platform_name=platform_name,
        home_dir=home_dir,
        appdata_dir=appdata_dir,
    )


def _resolve_platform_app_config(
    app_subpath: tuple[str, ...],
    platform_name: str,
    home_dir: Path,
    appdata_dir: Path,
) -> Path:
    if platform_name == PLATFORM_DARWIN:
        return home_dir / "Library" / "Application Support" / Path(*app_subpath)

    if platform_name == PLATFORM_WIN32:
        return appdata_dir / Path(*app_subpath)

    return home_dir / ".config" / Path(*app_subpath)


def _resolve_appdata_dir(appdata_dir: Path | None, home_dir: Path) -> Path:
    if appdata_dir is not None:
        return appdata_dir

    env_appdata = os.environ.get("APPDATA")
    if env_appdata:
        return Path(env_appdata)

    return home_dir / "AppData" / "Roaming"
