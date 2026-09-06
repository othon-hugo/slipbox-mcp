"""Immutable value objects for Slipbox domain modeling."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Final

from unidecode import unidecode

SLUG_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TAG_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*(?:\/[a-z0-9]+(?:-[a-z0-9]+)*)*$")
TIMESTAMP_PATTERN: Final[re.Pattern[str]] = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")
FILE_TARGET_PATTERN: Final[re.Pattern[str]] = re.compile(r"^\d{14}\.[a-z0-9-]+$")

MIN_ABSTRACT_LENGTH: Final[int] = 100
MAX_ABSTRACT_LENGTH: Final[int] = 300
ID_LENGTH: Final[int] = 14


@dataclass(frozen=True)
class NoteId:
    """Strict 14-digit immutable note identifier."""

    value: str

    def __post_init__(self) -> None:
        if len(self.value) != ID_LENGTH or not self.value.isdigit():
            raise ValueError(f"NoteId must contain exactly {ID_LENGTH} numeric digits, got: '{self.value}'")

    def __str__(self) -> str:
        return self.value


class MonotonicIdGenerator:
    """Generates strictly increasing 14-digit IDs even within sub-second intervals."""

    def __init__(self) -> None:
        self._last_id: int | None = None

    def generate(self) -> NoteId:
        """Produces the next monotonically ascending NoteId."""

        now = datetime.now(UTC)
        current_numeric = int(now.strftime("%Y%m%d%H%M%S"))

        if self._last_id is not None and current_numeric <= self._last_id:
            current_numeric = self._last_id + 1

        self._last_id = current_numeric

        return NoteId(value=f"{current_numeric:014d}")


@dataclass(frozen=True)
class Slug:
    """Normalized kebab-case file slug."""

    value: str

    def __post_init__(self) -> None:
        if not SLUG_PATTERN.match(self.value):
            raise ValueError(f"Slug must be non-empty kebab-case: '{self.value}'")

    @classmethod
    def from_title(cls, title: str) -> Slug:
        """Derives a normalized kebab-case slug from a human-readable title."""
        ascii_text = unidecode(title).lower()
        cleaned = re.sub(r"[^a-z0-9\s-]", "", ascii_text)
        slugified = re.sub(r"[\s-]+", "-", cleaned).strip("-")

        if not slugified:
            slugified = "sem-titulo"

        return cls(value=slugified)

    @classmethod
    def create(cls, raw: str) -> Slug:
        """Creates or normalizes a raw string into a Slug, stripping any 14-digit prefix."""
        clean = raw.strip()
        if "." in clean:
            prefix, rest = clean.split(".", 1)
            if len(prefix) == 14 and prefix.isdigit():
                clean = rest
        return cls.from_title(title=clean)

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class NoteAbstract:
    """Concise note abstract with strict length boundaries."""

    value: str

    def __post_init__(self) -> None:
        stripped = self.value.strip()
        length = len(stripped)

        if not (MIN_ABSTRACT_LENGTH <= length <= MAX_ABSTRACT_LENGTH):
            raise ValueError(f"NoteAbstract must contain between {MIN_ABSTRACT_LENGTH} and {MAX_ABSTRACT_LENGTH} characters, got {length}.")

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class TimestampDate:
    """Formatted timestamp matching YYYY-MM-DD HH:MM:SS."""

    value: str

    def __post_init__(self) -> None:
        if not TIMESTAMP_PATTERN.match(self.value):
            raise ValueError(f"TimestampDate must follow 'YYYY-MM-DD HH:MM:SS' format, got: '{self.value}'")

    def matches_id(self, note_id: NoteId) -> bool:
        """Verifies if numeric date digits match the NoteId characters."""
        digits = re.sub(r"\D", "", self.value)

        return digits == note_id.value

    def __str__(self) -> str:
        return self.value


@dataclass(frozen=True)
class Wikilink:
    """Represents an internal wikilink connection ([[target]] or [[target|alias]])."""

    raw: str
    target: str
    alias: str | None
    is_file_reference: bool
    is_placeholder: bool

    @classmethod
    def parse(cls, raw: str) -> Wikilink:
        """Parses a raw [[target|alias]] string into a structured Wikilink."""
        clean = raw.strip()
        if clean.startswith("[[") and clean.endswith("]]"):
            inner = clean[2:-2].strip()
        else:
            inner = clean

        if "|" in inner:
            target, alias = inner.split("|", maxsplit=1)
            target = target.strip()
            alias = alias.strip()
        else:
            target = inner
            alias = None

        is_file = bool(FILE_TARGET_PATTERN.match(target))

        return cls(
            raw=clean,
            target=target,
            alias=alias,
            is_file_reference=is_file,
            is_placeholder=not is_file,
        )

    def extract_note_id(self) -> NoteId | None:
        """Extracts the 14-digit NoteId if this link targets a concrete note file."""
        if not self.is_file_reference:
            return None

        return NoteId(value=self.target[:ID_LENGTH])


@dataclass(frozen=True)
class Tag:
    """Normalized lowercase kebab-case tag."""

    value: str

    def __post_init__(self) -> None:
        if not TAG_PATTERN.match(self.value):
            raise ValueError(f"Tag must be lowercase kebab-case: '{self.value}'")

    @classmethod
    def create(cls, raw: str) -> Tag | None:
        """Normalizes and creates a Tag from any raw string, returning None if invalid."""
        cleaned = str(raw).strip().lstrip("#")
        if not cleaned or cleaned.lower() == "none":
            return None

        ascii_text = unidecode(cleaned).lower()
        kebab = re.sub(r"[\s_]+", "-", ascii_text)
        kebab = re.sub(r"[^a-z0-9/-]", "", kebab).strip("-")
        if not kebab or not TAG_PATTERN.match(kebab):
            return None

        return cls(value=kebab)

    def __str__(self) -> str:
        return self.value
