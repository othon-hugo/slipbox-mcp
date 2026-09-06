"""CommonMark AST parser engine for Slipbox notes."""

from __future__ import annotations

import re
from typing import Any, Final

import yaml
from markdown_it import MarkdownIt

from slipbox.domain.enums import SupportedLanguage
from slipbox.domain.models import (
    GlossaryEntry,
    LinkEntry,
    NoteBody,
    NoteMetadata,
)
from slipbox.domain.value_objects import (
    NoteAbstract,
    NoteId,
    Tag,
    TimestampDate,
    Wikilink,
)
from slipbox.infrastructure.parser.plugins import (
    BLOCK_END_REGEX,
    BLOCK_START_REGEX,
    parse_bullet_entry,
)

H1_REGEX: Final[re.Pattern[str]] = re.compile(r"^#\s+(.+)$")


class AstEngine:
    """Parses raw Markdown documents into domain aggregates using CommonMark AST."""

    def __init__(self) -> None:
        self._md = MarkdownIt("commonmark")

    def parse(self, raw_content: str) -> tuple[NoteMetadata, NoteBody]:
        """Parses a full Zettelkasten Markdown document into metadata and structured body."""
        frontmatter_yaml, remainder = self._extract_frontmatter(raw_content=raw_content)
        metadata = self._parse_metadata(yaml_str=frontmatter_yaml)
        body = self._parse_body(content=remainder)

        return metadata, body

    def _extract_frontmatter(self, raw_content: str) -> tuple[str, str]:
        """Separates the YAML frontmatter block from the Markdown body."""
        lines = raw_content.splitlines(keepends=True)
        if not lines or lines[0].strip() != "---":
            raise ValueError("Document missing opening frontmatter delimiter '---'.")

        closing_index = -1
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                closing_index = i
                break

        if closing_index == -1:
            raise ValueError("Document missing closing frontmatter delimiter '---'.")

        frontmatter_yaml = "".join(lines[1:closing_index])
        remainder = "".join(lines[closing_index + 1 :])

        return frontmatter_yaml, remainder

    def _parse_metadata(self, yaml_str: str) -> NoteMetadata:
        """Parses and validates the YAML frontmatter dictionary."""
        data: dict[str, Any] = yaml.safe_load(yaml_str) or {}

        if "id" not in data or "title" not in data or "date" not in data:
            raise ValueError("Frontmatter missing mandatory fields: 'id', 'title', or 'date'.")

        abstract_val = data.get("abstract")
        abstract = NoteAbstract(value=str(abstract_val)) if abstract_val else None

        raw_tags = data.get("tags") or []
        tag_list = raw_tags if isinstance(raw_tags, list) else [raw_tags]
        tags = [t for raw_t in tag_list if (t := Tag.create(raw=str(raw_t))) is not None]

        raw_aliases = data.get("alias") or []
        alias_list = raw_aliases if isinstance(raw_aliases, list) else [raw_aliases]
        aliases = [str(a).strip() for a in alias_list if str(a).strip() and str(a).strip().lower() != "none"]

        language = SupportedLanguage(data.get("language", "pt"))

        return NoteMetadata(
            id=NoteId(value=str(data["id"])),
            title=str(data["title"]),
            abstract=abstract,
            date=TimestampDate(value=str(data["date"])),
            language=language,
            tags=tags,
            alias=aliases,
        )

    def _parse_body(self, content: str) -> NoteBody:
        """Extracts H1, subtitle, prose, and delimited blocks from body content."""
        lines = content.splitlines()
        h1_title = ""
        h1_subtitle: str | None = None
        prose_lines: list[str] = []
        link_entries: list[LinkEntry] = []
        glossary_entries: list[GlossaryEntry] = []
        current_block: str | None = None

        for line in lines:
            stripped = line.strip()

            if not h1_title and stripped.startswith("# "):
                h1_result = self._extract_h1(stripped=stripped)
                if h1_result:
                    h1_title, h1_subtitle = h1_result
                    continue

            new_block, is_delimiter = self._handle_block_delimiter(stripped=stripped, current_block=current_block)
            if is_delimiter:
                current_block = new_block
                continue

            self._consume_body_line(
                line=line,
                stripped=stripped,
                current_block=current_block,
                h1_found=bool(h1_title),
                link_entries=link_entries,
                glossary_entries=glossary_entries,
                prose_lines=prose_lines,
            )

        prose = "\n".join(prose_lines).strip()
        return NoteBody(
            raw_text=content.strip(),
            h1_title=h1_title,
            h1_subtitle=h1_subtitle,
            prose=prose,
            link_entries=link_entries,
            glossary_entries=glossary_entries,
        )

    def _extract_h1(self, stripped: str) -> tuple[str, str | None] | None:
        h1_match = H1_REGEX.match(stripped)
        if not h1_match:
            return None

        full_h1 = h1_match.group(1).strip()
        if ":" in full_h1:
            parts = full_h1.split(":", maxsplit=1)
            return parts[0].strip(), (parts[1].strip() if len(parts) > 1 else None)

        return full_h1, None

    def _handle_block_delimiter(self, stripped: str, current_block: str | None) -> tuple[str | None, bool]:
        start_match = BLOCK_START_REGEX.match(stripped)
        if start_match:
            return start_match.group(1).lower(), True

        if BLOCK_END_REGEX.match(stripped) and current_block is not None:
            return None, True

        return current_block, False

    def _consume_body_line(
        self,
        line: str,
        stripped: str,
        current_block: str | None,
        h1_found: bool,
        link_entries: list[LinkEntry],
        glossary_entries: list[GlossaryEntry],
        prose_lines: list[str],
    ) -> None:
        if current_block == "link-block":
            self._accumulate_link_entry(line=stripped, entries=link_entries)
        elif current_block == "glossary-block":
            self._accumulate_glossary_entry(line=stripped, entries=glossary_entries)
        elif h1_found:
            prose_lines.append(line)

    def _accumulate_link_entry(self, line: str, entries: list[LinkEntry]) -> None:
        entry_data = parse_bullet_entry(line=line)
        if entry_data:
            target, alias, desc = entry_data
            raw_wikilink = f"[[{target}|{alias}]]" if alias else f"[[{target}]]"
            entries.append(
                LinkEntry(
                    target=Wikilink.parse(raw=raw_wikilink),
                    description=desc,
                )
            )

    def _accumulate_glossary_entry(self, line: str, entries: list[GlossaryEntry]) -> None:
        entry_data = parse_bullet_entry(line=line)
        if entry_data:
            term, alias, defn = entry_data
            raw_wikilink = f"[[{term}|{alias}]]" if alias else f"[[{term}]]"
            entries.append(
                GlossaryEntry(
                    term=Wikilink.parse(raw=raw_wikilink),
                    definition=defn,
                )
            )
