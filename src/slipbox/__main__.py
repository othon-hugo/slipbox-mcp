"""Executable entrypoint for slipbox module."""

from __future__ import annotations


def main() -> None:
    """Delegates execution to the CLI interface."""

    from slipbox.interfaces.mcp.entrypoint import main as mcp_main

    mcp_main()


if __name__ == "__main__":
    main()
