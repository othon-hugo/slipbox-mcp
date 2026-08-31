"""
Slipbox MCP Server Package.

Provides Model Context Protocol (MCP) tooling for granular searching and
integrity-preserving creation, updating, and promotion of Zettelkasten notes.
"""

from typing import Final

from slipbox_mcp.server import create_server

__version__: Final[str] = "0.1.0"

__all__: Final[list[str]] = [
    "__version__",
    "create_server",
]
