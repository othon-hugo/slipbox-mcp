"""
Main execution module for python -m slipbox_mcp.
"""

from typing import Final

from slipbox_mcp.cli import main

__all__: Final[list[str]] = ["main"]


if __name__ == "__main__":
    main()
