"""Pure domain helpers for locating, extracting, and replacing Markdown heading sections."""

from __future__ import annotations

import re
from typing import Final

HEADING_PATTERN: Final[re.Pattern[str]] = re.compile(r"^(#{1,6})\s+(.+)$")


def find_section_span(lines: list[str], target_heading: str) -> tuple[int, int] | None:
    """Returns (start_idx, end_idx) for a Markdown heading section, ignoring code fences."""
    normalized_target = target_heading.lstrip("#").strip().lower()
    start_info = _find_heading_start(lines=lines, normalized_target=normalized_target)
    if start_info is None:
        return None
    start_idx, target_level = start_info
    end_idx = _find_heading_end(lines=lines, start_idx=start_idx + 1, target_level=target_level)
    return start_idx, end_idx


def extract_section(prose: str, target_heading: str) -> str | None:
    """Extracts the heading and content of a specific Markdown section from prose."""
    lines = prose.splitlines()
    span = find_section_span(lines=lines, target_heading=target_heading)
    if span is None:
        return None
    start_idx, end_idx = span
    return "\n".join(lines[start_idx:end_idx]).strip()


def replace_section_content(prose: str, target_heading: str, new_content: str) -> str | None:
    """Replaces only the content under a target heading, returning None if not found."""
    lines = prose.splitlines()
    span = find_section_span(lines=lines, target_heading=target_heading)
    if span is None:
        return None
    start_idx, end_idx = span
    replacement_lines = [lines[start_idx], "", new_content.strip(), ""]
    return "\n".join([*lines[:start_idx], *replacement_lines, *lines[end_idx:]]).strip()


def _find_heading_start(lines: list[str], normalized_target: str) -> tuple[int, int] | None:
    in_fence = False
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if not in_fence and (match := HEADING_PATTERN.match(stripped)) is not None and match.group(2).strip().lower() == normalized_target:
            return idx, len(match.group(1))
    return None


def _find_heading_end(lines: list[str], start_idx: int, target_level: int) -> int:
    in_fence = False
    for idx in range(start_idx, len(lines)):
        stripped = lines[idx].strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            continue
        if not in_fence and (match := HEADING_PATTERN.match(stripped)) is not None and len(match.group(1)) <= target_level:
            return idx
    return len(lines)
