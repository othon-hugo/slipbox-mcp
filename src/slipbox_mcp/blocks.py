"""
Markdown backmatter delimiter block operations for Slipbox notes.

Handles parsing, insertion, and removal of wikilinks within structured
'%% link-block %%' and '%% glossary-block %%' sections.
"""

import re
from typing import Final

# [Constants & Invariants]

BLOCK_LINK: Final[str] = "link-block"
BLOCK_GLOSSARY: Final[str] = "glossary-block"
SUPPORTED_BLOCKS: Final[tuple[str, ...]] = (BLOCK_LINK, BLOCK_GLOSSARY)


# [Public API Entrypoints]


def format_link_bullet(target: str, description: str | None = None) -> str:
    """Formats a target wikilink and optional description into a bullet string."""
    clean_target = target.strip()
    if clean_target.startswith("[[") and clean_target.endswith("]]"):
        clean_target = clean_target[2:-2].strip()

    if description and description.strip():
        return f"- [[{clean_target}]]: {description.strip()}"

    return f"- [[{clean_target}]]"


def insert_link_into_content(content: str, block_type: str, new_line: str) -> str:
    """Inserts a markdown link bullet into the specified backmatter block.

    If the block exists, appends the line inside the delimiter; otherwise creates it.
    """
    pattern = _compile_block_pattern(block_type=block_type)
    match = pattern.search(content)

    if not match:
        stripped = content.rstrip()
        return f"{stripped}\n\n%% {block_type}\n{new_line}\n%%\n"

    header = match.group(1)
    inner = match.group(2).strip()

    if new_line in inner:
        return content

    new_inner = f"{inner}\n{new_line}" if inner else new_line
    start, end = match.span()

    return content[:start] + f"{header}{new_inner}\n%%" + content[end:]


def remove_link_from_content(
    content: str,
    block_type: str,
    target_patterns: list[str],
) -> str:
    """Removes any link line referencing the given target patterns from a block."""
    pattern = _compile_block_pattern(block_type=block_type)
    match = pattern.search(content)

    if not match:
        return content

    header = match.group(1)
    inner = match.group(2)
    lines = inner.splitlines()
    retained_lines: list[str] = []

    for line in lines:
        if not _line_matches_any_target(line=line, targets=target_patterns):
            retained_lines.append(line)

    start, end = match.span()
    new_inner = "\n".join(retained_lines).strip()

    if new_inner:
        replacement = f"{header}{new_inner}\n%%"
    else:
        replacement = f"%% {block_type}\n%%"

    return content[:start] + replacement + content[end:]


def parse_block_items(block_text: str) -> list[tuple[str, str]]:
    """Parses markdown bullet lines inside a delimited block into (target, description) pairs."""
    results: list[tuple[str, str]] = []
    bullet_re = re.compile(
        r"^-\s*\[\[([^\]|]+)(?:\|[^\]]*)?\]\](?:\s*[:\-–—]\s*(.*))?$",
        re.MULTILINE,
    )

    for match in bullet_re.finditer(block_text):
        target = match.group(1).strip()
        desc = (match.group(2) or "").strip()
        results.append((target, desc))

    return results


# [Private Helper Functions]


def _compile_block_pattern(block_type: str) -> re.Pattern[str]:
    return re.compile(
        rf"(%%\s*{re.escape(block_type)}\b[^\n]*\n)(.*?)(\n\s*%%|%%)",
        re.DOTALL,
    )


def _line_matches_any_target(line: str, targets: list[str]) -> bool:
    for target in targets:
        if not target:
            continue
        if f"[[{target}]]" in line or f"[[{target}:" in line or f"[[{target}|" in line:
            return True

    return False


__all__: Final[list[str]] = [
    "BLOCK_GLOSSARY",
    "BLOCK_LINK",
    "SUPPORTED_BLOCKS",
    "format_link_bullet",
    "insert_link_into_content",
    "parse_block_items",
    "remove_link_from_content",
]
