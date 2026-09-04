"""
Markdown parser and serializer for Slipbox Zettelkasten notes.
Handles YAML frontmatter, H1 headings, wikilinks, and delimited %% blocks.
"""

import re
from pathlib import Path
from typing import Any, Final

import yaml

from slipbox_mcp.models import NoteDocument, NoteFrontmatter

# [Constants & Regex Patterns]

FRONTMATTER_DELIMITER: Final[str] = "---"
FRONTMATTER_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^---\s*\n(.*?)\n---\s*\n",
    re.DOTALL,
)

H1_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^#\s+(.+)$",
    re.MULTILINE,
)

WIKILINK_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"\[\[([^\]|]+)(?:\|[^\]]*)?\]\]",
)

LINK_BLOCK_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"%%\s*link-block\s*\n(.*?)\n\s*%%",
    re.DOTALL | re.IGNORECASE,
)

GLOSSARY_BLOCK_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"%%\s*glossary-block\s*\n(.*?)\n\s*%%",
    re.DOTALL | re.IGNORECASE,
)

FILENAME_PARSER_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^(\d{14})\.(.+)\.md$",
    re.IGNORECASE,
)

FALLBACK_ID_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"^(\d{14})",
)


# [Public Parsing API]


def parse_note_content(
    content: str,
    file_path: Path | str,
    folder: str = "notes",
) -> NoteDocument:
    """Parses raw note text into a structured NoteDocument."""
    path_obj = Path(file_path)
    relative_path = f"{folder}/{path_obj.name}" if folder else path_obj.name

    frontmatter_dict, content_without_fm = _extract_frontmatter(content=content)
    id_from_file, slug_from_file = _parse_filename(filename=path_obj.name)

    frontmatter = _build_frontmatter_model(
        data=frontmatter_dict,
        fallback_id=id_from_file,
        fallback_title=slug_from_file,
    )

    h1_title, h1_subtitle, content_after_h1 = _extract_h1_heading(
        content=content_without_fm,
    )

    link_block_raw = _extract_block(
        pattern=LINK_BLOCK_PATTERN,
        content=content_after_h1,
    )

    glossary_block_raw = _extract_block(
        pattern=GLOSSARY_BLOCK_PATTERN,
        content=content_after_h1,
    )

    body_text = _extract_body_text(content=content_after_h1)
    wikilinks = _extract_wikilinks(content=content)
    char_count = len(content.strip())

    return NoteDocument(
        id=frontmatter.id,
        slug=slug_from_file,
        folder=folder,
        relative_path=relative_path,
        absolute_path=str(path_obj.resolve()),
        frontmatter=frontmatter,
        raw_content=content,
        h1_title=h1_title or frontmatter.title,
        h1_subtitle=h1_subtitle,
        body=body_text,
        link_block_raw=link_block_raw,
        glossary_block_raw=glossary_block_raw,
        wikilinks=wikilinks,
        char_count=char_count,
        is_valid_zettelkasten=True,
        validation_errors=[],
    )


def serialize_note(
    frontmatter: NoteFrontmatter,
    title: str,
    subtitle: str | None = None,
    body: str = "",
    link_block: dict[str, str] | list[str] | str | None = None,
    glossary_block: dict[str, str] | list[str] | str | None = None,
) -> str:
    """Serializes note components into standard Zettelkasten Markdown format."""
    fm_dict: dict[str, Any] = {
        "id": frontmatter.id,
        "title": frontmatter.title,
        "date": frontmatter.date,
        "language": frontmatter.language,
    }

    if frontmatter.alias:
        fm_dict["alias"] = frontmatter.alias

    if frontmatter.tags:
        fm_dict["tags"] = frontmatter.tags
    else:
        fm_dict["tags"] = []

    yaml_dump = yaml.dump(
        fm_dict,
        sort_keys=False,
        allow_unicode=True,
        default_flow_style=False,
    )

    sections: list[str] = [
        f"{FRONTMATTER_DELIMITER}\n{yaml_dump}{FRONTMATTER_DELIMITER}",
    ]

    h1_text = f"# {title}: {subtitle}" if subtitle else f"# {title}"
    sections.append(h1_text)

    trimmed_body = body.strip()
    if trimmed_body:
        sections.append(trimmed_body)

    formatted_link_block = _format_delimited_block(
        block_name="link-block",
        content=link_block,
    )
    if formatted_link_block:
        sections.append(formatted_link_block)

    formatted_glossary_block = _format_delimited_block(
        block_name="glossary-block",
        content=glossary_block,
    )
    if formatted_glossary_block:
        sections.append(formatted_glossary_block)

    output = "\n\n".join(sections) + "\n"

    return output


def parse_wikilink_targets(content: str) -> list[str]:
    """Extracts all target names referenced inside [[wikilinks]]."""
    return _extract_wikilinks(content=content)


# [Internal Parsing Subroutines]


def _extract_frontmatter(content: str) -> tuple[dict[str, Any], str]:
    match = FRONTMATTER_PATTERN.match(content)
    if not match:
        return {}, content

    raw_yaml = match.group(1)
    content_without_fm = content[match.end() :]

    try:
        data = yaml.safe_load(raw_yaml)
        if isinstance(data, dict):
            return data, content_without_fm
    except yaml.YAMLError:
        pass

    return {}, content_without_fm


def _parse_filename(filename: str) -> tuple[str, str]:
    match = FILENAME_PARSER_PATTERN.match(filename)
    if match:
        return match.group(1), match.group(2)

    id_match = FALLBACK_ID_PATTERN.match(filename)
    if id_match:
        extracted_id = id_match.group(1)
        remaining = filename[len(extracted_id) :].lstrip("._-").removesuffix(".md")
        return extracted_id, remaining or extracted_id

    stem = Path(filename).stem
    return "", stem


def _build_frontmatter_model(
    data: dict[str, Any],
    fallback_id: str,
    fallback_title: str,
) -> NoteFrontmatter:
    note_id = str(data.get("id", "")).strip() or fallback_id
    title = str(data.get("title", "")).strip() or fallback_title
    date_str = str(data.get("date", "")).strip()
    language = str(data.get("language", "pt")).strip() or "pt"

    raw_tags = data.get("tags")
    tags: list[str] = []
    if isinstance(raw_tags, list):
        tags = [str(t).strip() for t in raw_tags if t is not None and str(t).strip()]
    elif isinstance(raw_tags, str) and raw_tags.strip():
        tags = [raw_tags.strip()]

    raw_alias = data.get("alias")
    alias: list[str] = []
    if isinstance(raw_alias, list):
        alias = [str(a).strip() for a in raw_alias if a is not None and str(a).strip()]
    elif isinstance(raw_alias, str) and raw_alias.strip():
        alias = [raw_alias.strip()]

    return NoteFrontmatter(
        id=note_id,
        title=title,
        date=date_str,
        language=language,
        tags=tags,
        alias=alias,
    )


def _extract_h1_heading(content: str) -> tuple[str, str | None, str]:
    match = H1_PATTERN.search(content)
    if not match:
        return "", None, content

    full_heading = match.group(1).strip()
    content_after = content[match.end() :]

    if ":" in full_heading:
        parts = full_heading.split(":", 1)
        return parts[0].strip(), parts[1].strip(), content_after

    return full_heading, None, content_after


def _extract_block(pattern: re.Pattern[str], content: str) -> str | None:
    match = pattern.search(content)
    if match:
        return match.group(1).strip()

    return None


def _extract_body_text(content: str) -> str:
    cleaned = LINK_BLOCK_PATTERN.sub("", content)
    cleaned = GLOSSARY_BLOCK_PATTERN.sub("", cleaned)
    return cleaned.strip()


def _extract_wikilinks(content: str) -> list[str]:
    raw_targets = WIKILINK_PATTERN.findall(content)
    seen: set[str] = set()
    unique_targets: list[str] = []

    for target in raw_targets:
        normalized = target.strip()
        if normalized and normalized not in seen:
            seen.add(normalized)
            unique_targets.append(normalized)

    return unique_targets


def _format_delimited_block(
    block_name: str,
    content: dict[str, str] | list[str] | str | None,
) -> str | None:
    if content is None:
        return None

    if isinstance(content, dict):
        lines: list[str] = []
        for key, value in content.items():
            k_clean = str(key).strip()
            v_clean = str(value).strip()
            if not k_clean:
                continue
            if not (k_clean.startswith("[[") and k_clean.endswith("]]")):
                target = f"[[{k_clean}]]"
            else:
                target = k_clean
            if v_clean:
                lines.append(f"- {target}: {v_clean}")
            else:
                lines.append(f"- {target}")
        inner = "\n".join(lines)
    elif isinstance(content, list):
        lines = []
        for item in content:
            stripped = item.strip()
            if not stripped:
                continue
            if not stripped.startswith("-"):
                lines.append(f"- {stripped}")
            else:
                lines.append(stripped)
        inner = "\n".join(lines)
    else:
        inner = content.strip()

    if not inner:
        return f"%% {block_name}\n%%"

    return f"%% {block_name}\n{inner}\n%%"


__all__: Final[list[str]] = [
    "FALLBACK_ID_PATTERN",
    "FILENAME_PARSER_PATTERN",
    "FRONTMATTER_DELIMITER",
    "FRONTMATTER_PATTERN",
    "GLOSSARY_BLOCK_PATTERN",
    "H1_PATTERN",
    "LINK_BLOCK_PATTERN",
    "WIKILINK_PATTERN",
    "parse_note_content",
    "parse_wikilink_targets",
    "serialize_note",
]
