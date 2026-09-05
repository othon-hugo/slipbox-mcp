"""
Integrity validation and normalization rules for Slipbox Zettelkasten notes.
Enforces frontmatter schema, timestamp ID formats, slug conventions, and note structure.
"""

import re
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Final

from unidecode import unidecode

from slipbox_mcp.blocks import parse_block_items
from slipbox_mcp.models import NoteDocument, NoteFrontmatter, NoteLintReport

# [Constants & Invariants]

TIMESTAMP_ID_LENGTH: Final[int] = 14
TIMESTAMP_ID_PATTERN: Final[re.Pattern[str]] = re.compile(r"^\d{14}$")
DATE_FORMAT_READABLE: Final[str] = "%Y-%m-%d %H:%M:%S"
DATE_FORMAT_ID: Final[str] = "%Y%m%d%H%M%S"

SLUG_NON_ALPHANUM_PATTERN: Final[re.Pattern[str]] = re.compile(r"[^a-z0-9]+")
SLUG_REPEATED_HYPHENS_PATTERN: Final[re.Pattern[str]] = re.compile(r"-+")
FILENAME_FORMAT_PATTERN: Final[re.Pattern[str]] = re.compile(r"^(\d{14})\.([a-z0-9]+(?:-[a-z0-9]+)*)\.md$")

MIN_PERMANENT_NOTE_CHAR_COUNT: Final[int] = 200
MIN_PERMANENT_NOTE_LINKS: Final[int] = 5
MIN_PERMANENT_NOTE_GLOSSARY_ITEMS: Final[int] = 5


# [Domain Generator Class]


class TimestampGenerator:
    """Thread-safe monotonic timestamp and ID generator."""

    def __init__(self) -> None:
        self._lock: threading.Lock = threading.Lock()
        self._last_id: str = ""

    def generate(self, now: datetime | None = None) -> tuple[str, str]:
        """Generates unique 14-digit ID and human-readable date.

        Guarantees strict monotonic progression under concurrent access.
        """
        current = now or datetime.now().astimezone()
        candidate = current.strftime(DATE_FORMAT_ID)

        with self._lock:
            if now is None and candidate <= self._last_id:
                try:
                    last_dt = datetime.strptime(self._last_id, DATE_FORMAT_ID).replace(
                        tzinfo=current.tzinfo,
                    )
                    current = last_dt + timedelta(seconds=1)
                    candidate = current.strftime(DATE_FORMAT_ID)
                except ValueError:
                    pass

            if now is None:
                self._last_id = candidate

        return candidate, current.strftime(DATE_FORMAT_READABLE)


_default_generator: Final[TimestampGenerator] = TimestampGenerator()


# [Public Normalization & Generation API]


def generate_timestamp_and_date(
    now: datetime | None = None,
    generator: TimestampGenerator | None = None,
) -> tuple[str, str]:
    """Generates a synchronized unique timestamp ID and human-readable date."""
    gen = generator or _default_generator
    return gen.generate(now=now)


def generate_timestamp_id(
    now: datetime | None = None,
    generator: TimestampGenerator | None = None,
) -> str:
    """Generates a unique 14-digit timestamp ID in AAAAMMDDHHMMSS 24-hour format."""
    id_str, _ = generate_timestamp_and_date(now=now, generator=generator)
    return id_str


def generate_formatted_date(now: datetime | None = None) -> str:
    """Generates a human-readable timestamp in AAAA-MM-DD HH:MM:SS 24-hour format."""
    current = now or datetime.now().astimezone()
    return current.strftime(DATE_FORMAT_READABLE)


def generate_slug(text: str) -> str:
    """Converts a title into a clean, normalized kebab-case slug."""
    ascii_text = unidecode(text).lower()
    cleaned = SLUG_NON_ALPHANUM_PATTERN.sub("-", ascii_text)
    collapsed = SLUG_REPEATED_HYPHENS_PATTERN.sub("-", cleaned)
    slug = collapsed.strip("-")

    return slug or "untitled"


def build_filename(timestamp_id: str, slug: str) -> str:
    """Combines a timestamp ID and slug into standard filename format."""
    return f"{timestamp_id}.{slug}.md"


# [Public Validation API]


def is_valid_timestamp_id(id_str: str) -> bool:
    """Verifies that an ID is composed strictly of 14 numerical digits."""
    return bool(TIMESTAMP_ID_PATTERN.match(id_str))


def validate_frontmatter(frontmatter: NoteFrontmatter) -> list[str]:
    """Validates required fields and formatting in NoteFrontmatter."""
    errors: list[str] = []

    if not frontmatter.id:
        errors.append("Frontmatter 'id' is required.")
    elif not is_valid_timestamp_id(frontmatter.id):
        errors.append(
            f"Frontmatter 'id' '{frontmatter.id}' must be 14 digits (AAAAMMDDHHMMSS).",
        )

    if not frontmatter.title.strip():
        errors.append("Frontmatter 'title' must not be empty.")

    if not frontmatter.date.strip():
        errors.append("Frontmatter 'date' must not be empty.")

    if not frontmatter.language.strip():
        errors.append("Frontmatter 'language' must not be empty.")

    return errors


def validate_timestamp_date_consistency(id_str: str, date_str: str) -> list[str]:
    """Validates that the 14-digit ID aligns with the timestamp in the date field."""
    errors: list[str] = []
    clean_id = id_str.strip()
    clean_date = date_str.strip()

    if not is_valid_timestamp_id(id_str=clean_id):
        errors.append(f"Invalid timestamp ID '{clean_id}'. Expected 14 numeric digits.")
        return errors

    date_digits = re.sub(r"[^\d]", "", clean_date)
    if len(date_digits) >= 14:
        if date_digits[:14] != clean_id:
            errors.append(
                f"Frontmatter 'id' ({clean_id}) does not match timestamp in 'date' ({clean_date}).",
            )
    elif len(date_digits) >= 8:
        if date_digits[:8] != clean_id[:8]:
            errors.append(
                f"Frontmatter 'id' date prefix ({clean_id[:8]}) does not match 'date' ({clean_date}).",
            )
    else:
        errors.append(
            f"Frontmatter 'date' '{clean_date}' contains insufficient numeric components to match ID.",
        )

    return errors


def validate_filename_format(filename: str, expected_id: str | None = None) -> list[str]:
    """Validates that a filename follows the YYYYMMDDHHMMSS.slug.md pattern."""
    errors: list[str] = []
    clean_name = Path(filename.strip()).name
    match = FILENAME_FORMAT_PATTERN.match(clean_name)
    if not match:
        errors.append(
            f"Filename '{clean_name}' does not conform to required 'YYYYMMDDHHMMSS.slug.md' format.",
        )
        return errors

    fn_id, slug = match.group(1), match.group(2)
    if expected_id and fn_id != expected_id:
        errors.append(
            f"Filename ID '{fn_id}' does not match expected note ID '{expected_id}'.",
        )

    if not slug or slug.startswith("-") or slug.endswith("-"):
        errors.append(f"Filename slug '{slug}' is not a valid kebab-case slug.")

    return errors


def validate_markdown_syntax(content: str, expected_title: str | None = None) -> list[str]:
    """Validates markdown heading hierarchy, delimiter closures, and frontmatter boundaries."""
    errors: list[str] = []
    stripped = content.strip()

    if not stripped.startswith("---"):
        errors.append("Note content must start with YAML frontmatter delimiter '---' on line 1.")

    fm_match = re.match(r"^---\s*\n(.*?)\n---\s*\n", stripped, re.DOTALL)
    if not fm_match:
        errors.append("Note YAML frontmatter is not properly closed with '---'.")

    after_fm = stripped[fm_match.end() :] if fm_match else stripped

    h1_matches = list(re.finditer(r"^#\s+(.+)$", after_fm, re.MULTILINE))
    if len(h1_matches) == 0:
        errors.append("Note must have an H1 header (# Title).")
    elif len(h1_matches) > 1:
        errors.append(f"Note must have exactly one top-level H1 header, found {len(h1_matches)}.")
    elif expected_title is not None and h1_matches:
        raw_h1 = h1_matches[0].group(1).strip()
        h1_main_title = raw_h1.split(":", 1)[0].strip() if ":" in raw_h1 else raw_h1
        if h1_main_title.lower() != expected_title.strip().lower():
            errors.append(
                f"H1 title '{h1_main_title}' does not match frontmatter title '{expected_title}'.",
            )

    open_brackets = content.count("[[")
    close_brackets = content.count("]]")
    if open_brackets != close_brackets:
        errors.append(f"Mismatched wikilink brackets: {open_brackets} '[[' vs {close_brackets} ']]'.")

    percent_count = content.count("%%")
    if percent_count % 2 != 0:
        errors.append("Unclosed '%%' block delimiter found in markdown content.")

    return errors


def validate_permanent_note_integrity(
    doc: NoteDocument,
    min_char_count: int = MIN_PERMANENT_NOTE_CHAR_COUNT,
    min_links: int = MIN_PERMANENT_NOTE_LINKS,
    min_glossary: int = MIN_PERMANENT_NOTE_GLOSSARY_ITEMS,
) -> list[str]:
    """Validates structural completeness and permanent Zettelkasten criteria for a note."""
    errors: list[str] = []

    # 1. Frontmatter schema and required fields
    errors.extend(validate_frontmatter(frontmatter=doc.frontmatter))

    # 2. Synchronized ID with frontmatter date
    errors.extend(
        validate_timestamp_date_consistency(
            id_str=doc.frontmatter.id,
            date_str=doc.frontmatter.date,
        )
    )

    # 3. Filename format and ID alignment
    filename = Path(doc.relative_path).name if doc.relative_path else ""
    if filename:
        errors.extend(
            validate_filename_format(
                filename=filename,
                expected_id=doc.frontmatter.id,
            )
        )

    # 4. Markdown text structure and syntax
    errors.extend(
        validate_markdown_syntax(
            content=doc.raw_content,
            expected_title=doc.frontmatter.title,
        )
    )

    # 5. Character count threshold
    if doc.char_count < min_char_count:
        errors.append(
            f"Note content is {doc.char_count} chars, below recommended threshold of {min_char_count}.",
        )

    # 6. link-block presence and >= 5 valid references
    if doc.link_block_raw is None:
        errors.append("Permanent note must include a '%% link-block %%' section.")
    else:
        link_items = parse_block_items(block_text=doc.link_block_raw)
        valid_links = [target for target, _ in link_items if target.strip()]
        if len(valid_links) < min_links:
            errors.append(
                f"Permanent note must have at least {min_links} valid references in '%% link-block %%' (found {len(valid_links)}).",
            )

    # 7. glossary-block presence and >= 5 valid elements
    if doc.glossary_block_raw is None:
        errors.append("Permanent note must include a '%% glossary-block %%' section.")
    else:
        glossary_items = parse_block_items(block_text=doc.glossary_block_raw)
        valid_glossary = [term for term, _ in glossary_items if term.strip()]
        if len(valid_glossary) < min_glossary:
            errors.append(
                f"Permanent note must have at least {min_glossary} elements in '%% glossary-block %%' (found {len(valid_glossary)}).",
            )

    return errors


def lint_note_document(doc: NoteDocument) -> NoteLintReport:
    """Generates a comprehensive lint report for any note in the vault."""
    all_errors = validate_permanent_note_integrity(doc=doc)

    link_items = parse_block_items(block_text=doc.link_block_raw) if doc.link_block_raw else []
    glossary_items = parse_block_items(block_text=doc.glossary_block_raw) if doc.glossary_block_raw else []

    is_valid_for_promotion = len(all_errors) == 0

    if doc.folder != "notes":
        blocking_errors: list[str] = []
        warnings: list[str] = []
        for err in all_errors:
            if "Permanent note must" in err or "below recommended threshold" in err:
                warnings.append(err)
            else:
                blocking_errors.append(err)
    else:
        blocking_errors = all_errors
        warnings = []

    return NoteLintReport(
        id=doc.id,
        title=doc.frontmatter.title,
        relative_path=doc.relative_path,
        folder=doc.folder,
        is_valid_for_promotion=is_valid_for_promotion,
        errors=blocking_errors,
        warnings=warnings,
        link_count=len(link_items),
        glossary_count=len(glossary_items),
    )


__all__: Final[list[str]] = [
    "DATE_FORMAT_ID",
    "DATE_FORMAT_READABLE",
    "FILENAME_FORMAT_PATTERN",
    "MIN_PERMANENT_NOTE_CHAR_COUNT",
    "MIN_PERMANENT_NOTE_GLOSSARY_ITEMS",
    "MIN_PERMANENT_NOTE_LINKS",
    "SLUG_NON_ALPHANUM_PATTERN",
    "SLUG_REPEATED_HYPHENS_PATTERN",
    "TIMESTAMP_ID_LENGTH",
    "TIMESTAMP_ID_PATTERN",
    "TimestampGenerator",
    "build_filename",
    "generate_formatted_date",
    "generate_slug",
    "generate_timestamp_and_date",
    "generate_timestamp_id",
    "is_valid_timestamp_id",
    "lint_note_document",
    "validate_filename_format",
    "validate_frontmatter",
    "validate_markdown_syntax",
    "validate_permanent_note_integrity",
    "validate_timestamp_date_consistency",
]
