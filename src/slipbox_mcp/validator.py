"""
Integrity validation and normalization rules for Slipbox Zettelkasten notes.
Enforces frontmatter schema, timestamp ID formats, slug conventions, and note structure.
"""

import re
import threading
from datetime import datetime, timedelta
from typing import Final

from unidecode import unidecode

from slipbox_mcp.models import NoteDocument, NoteFrontmatter

# [Constants & Invariants]

TIMESTAMP_ID_LENGTH: Final[int] = 14
TIMESTAMP_ID_PATTERN: Final[re.Pattern[str]] = re.compile(r"^\d{14}$")
DATE_FORMAT_READABLE: Final[str] = "%Y-%m-%d %H:%M:%S"
DATE_FORMAT_ID: Final[str] = "%Y%m%d%H%M%S"

SLUG_NON_ALPHANUM_PATTERN: Final[re.Pattern[str]] = re.compile(r"[^a-z0-9]+")
SLUG_REPEATED_HYPHENS_PATTERN: Final[re.Pattern[str]] = re.compile(r"-+")

MIN_PERMANENT_NOTE_CHAR_COUNT: Final[int] = 200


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


def validate_permanent_note_integrity(
    doc: NoteDocument,
    min_char_count: int = MIN_PERMANENT_NOTE_CHAR_COUNT,
) -> list[str]:
    """Validates structural completeness of a permanent note."""
    errors = validate_frontmatter(frontmatter=doc.frontmatter)

    if not doc.h1_title:
        errors.append("Note must have an H1 header (# Title).")

    if doc.char_count < min_char_count:
        errors.append(
            f"Note content is {doc.char_count} chars, below recommended threshold of {min_char_count}.",
        )

    if doc.link_block_raw is None:
        errors.append("Permanent note should include a '%% link-block %%' section.")

    if doc.glossary_block_raw is None:
        errors.append("Permanent note should include a '%% glossary-block %%' section.")

    return errors


__all__: Final[list[str]] = [
    "DATE_FORMAT_ID",
    "DATE_FORMAT_READABLE",
    "MIN_PERMANENT_NOTE_CHAR_COUNT",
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
    "validate_frontmatter",
    "validate_permanent_note_integrity",
]
