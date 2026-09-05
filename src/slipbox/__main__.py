"""Executable entrypoint for slipbox module."""

from __future__ import annotations


def main() -> None:
    """Delegates execution to the CLI interface."""

    from slipbox.interfaces.cli.main import main as cli_main

    cli_main()


if __name__ == "__main__":
    main()
