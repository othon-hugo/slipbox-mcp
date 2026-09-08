"""Custom tokenizer helpers and plugins for Slipbox syntax."""

from __future__ import annotations

import re
from typing import Final

WIKILINK_REGEX: Final[re.Pattern[str]] = re.compile(r"\[\[([^\|\]]+)(?:\|([^\]]+))?\]\]")
BLOCK_START_REGEX: Final[re.Pattern[str]] = re.compile(r"^\s*%%\s*([\w-]+)(?:\s*%%)?\s*$")
BLOCK_END_REGEX: Final[re.Pattern[str]] = re.compile(r"^\s*%%\s*$")
BULLET_ENTRY_REGEX: Final[re.Pattern[str]] = re.compile(r"^\s*-\s*\[\[([^\|\]]+)(?:\|([^\]]+))?\]\]\s*:\s*(.*)$")


def parse_bullet_entry(line: str) -> tuple[str, str | None, str] | None:
    """Extracts target, alias, and description/definition from a bullet entry line."""
    match = BULLET_ENTRY_REGEX.match(line)
    if not match:
        return None

    target, alias, content = match.groups()

    return target.strip(), alias.strip() if alias else None, content.strip()
