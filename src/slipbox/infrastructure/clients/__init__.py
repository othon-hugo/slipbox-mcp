"""Declarative registry for supported MCP clients and IDEs."""

from __future__ import annotations

from slipbox.infrastructure.clients.registry import (
    CLIENT_SPECS,
    ClientId,
    ClientSpec,
    McpScope,
    get_client_spec,
    resolve_global_asset_root,
    resolve_mcp_config_path,
)

__all__ = [
    "CLIENT_SPECS",
    "ClientId",
    "ClientSpec",
    "McpScope",
    "get_client_spec",
    "resolve_global_asset_root",
    "resolve_mcp_config_path",
]
