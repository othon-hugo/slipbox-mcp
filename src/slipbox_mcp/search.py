"""
Granular search engine for Slipbox notes.
Supports full-text, regex, metadata filtering, block targeting, and graph traversal.
"""

import re
from pathlib import Path
from typing import Final

from slipbox_mcp.exceptions import InvalidQueryError
from slipbox_mcp.models import (
    NoteDocument,
    NoteSearchResult,
    SearchBlockTarget,
    SearchFilter,
    SearchMatchSnippet,
    SearchResults,
    TagMatchMode,
)
from slipbox_mcp.vault import SlipboxVault

# [Constants & Invariants]

MAX_SNIPPETS_PER_NOTE: Final[int] = 5
MAX_SNIPPET_LINE_LENGTH: Final[int] = 200
DEFAULT_SEARCH_LIMIT: Final[int] = 50


# [Domain Class]


class SlipboxSearchEngine:
    """Executes granular filter and full-text queries across the Slipbox note graph."""

    def __init__(self, vault: SlipboxVault) -> None:
        if vault is None:
            raise TypeError("SlipboxSearchEngine: 'vault' dependency cannot be None.")

        self._vault: SlipboxVault = vault

    # [Public Search API]

    def search(self, filter_params: SearchFilter) -> SearchResults:
        """Applies metadata, graph, and content filters to find matching notes."""
        all_notes = self._vault.load_all_notes(folder=filter_params.folder)

        # 1. Graph and Relationship filtering
        filtered_notes = self._filter_by_relationships(
            notes=all_notes,
            links_to=filter_params.links_to,
            links_from=filter_params.links_from,
            orphans_only=filter_params.orphans_only,
        )

        # 2. Metadata filtering
        filtered_notes = self._filter_by_metadata(
            notes=filtered_notes,
            language=filter_params.language,
            tags=filter_params.tags,
            tag_mode=filter_params.tag_match_mode,
            date_from=filter_params.date_from,
            date_to=filter_params.date_to,
        )

        # 3. Content and block matching
        matched_results: list[NoteSearchResult] = []

        if filter_params.query:
            regex_pattern = self._compile_query_pattern(
                query=filter_params.query,
                is_regex=filter_params.is_regex,
            )

            for note in filtered_notes:
                target_text = self._extract_search_target_text(
                    note=note,
                    block_target=filter_params.block_target,
                )

                snippets = self._find_snippets(
                    text=target_text,
                    pattern=regex_pattern,
                    max_snippets=MAX_SNIPPETS_PER_NOTE,
                )

                title_matched = bool(regex_pattern.search(note.frontmatter.title))

                if snippets or title_matched:
                    matched_results.append(
                        NoteSearchResult(
                            id=note.id,
                            title=note.frontmatter.title,
                            folder=note.folder,
                            relative_path=note.relative_path,
                            language=note.frontmatter.language,
                            tags=note.frontmatter.tags,
                            snippets=snippets,
                            char_count=note.char_count,
                            wikilinks_count=len(note.wikilinks),
                        ),
                    )
        else:
            for note in filtered_notes:
                matched_results.append(
                    NoteSearchResult(
                        id=note.id,
                        title=note.frontmatter.title,
                        folder=note.folder,
                        relative_path=note.relative_path,
                        language=note.frontmatter.language,
                        tags=note.frontmatter.tags,
                        snippets=[],
                        char_count=note.char_count,
                        wikilinks_count=len(note.wikilinks),
                    ),
                )

        total = len(matched_results)
        offset = filter_params.offset
        limit = filter_params.limit or DEFAULT_SEARCH_LIMIT
        paginated = matched_results[offset : offset + limit]

        return SearchResults(
            total=total,
            limit=limit,
            offset=offset,
            results=paginated,
        )

    # [Private Relationship Filtering Subroutines]

    def _filter_by_relationships(
        self,
        notes: list[NoteDocument],
        links_to: str | None,
        links_from: str | None,
        orphans_only: bool,
    ) -> list[NoteDocument]:
        if not links_to and not links_from and not orphans_only:
            return notes

        if links_to:
            target = links_to.strip().removesuffix(".md")
            target_lower = target.lower()
            referencing_ids = (
                self._vault.incoming_links.get(links_to)
                or self._vault.incoming_links.get(target)
                or self._vault.incoming_links.get(target_lower)
                or set()
            )
            return [
                n
                for n in notes
                if n.id in referencing_ids
                or any(
                    target == link
                    or target_lower == link.lower()
                    or target_lower in link.lower()
                    for link in n.wikilinks
                )
            ]

        if links_from:
            source_doc = self._vault.get_note(identifier=links_from)
            if not source_doc:
                return []
            referenced_targets = {
                link.strip().removesuffix(".md").lower()
                for link in source_doc.wikilinks
            }
            return [
                n
                for n in notes
                if (
                    n.id.lower() in referenced_targets
                    or n.frontmatter.title.lower() in referenced_targets
                    or Path(n.relative_path).name.lower() in referenced_targets
                    or Path(n.relative_path).stem.lower() in referenced_targets
                )
            ]

        if orphans_only:
            orphan_ids = self._vault.orphan_ids
            return [n for n in notes if n.id in orphan_ids]

        return notes

    # [Private Metadata Filtering Subroutines]

    def _filter_by_metadata(
        self,
        notes: list[NoteDocument],
        language: str | None,
        tags: list[str] | None,
        tag_mode: TagMatchMode,
        date_from: str | None,
        date_to: str | None,
    ) -> list[NoteDocument]:
        results: list[NoteDocument] = []

        clean_tags = [t.lower().strip() for t in tags if t] if tags else []
        norm_date_from = self._normalize_date_comparison(value=date_from)
        norm_date_to = self._normalize_date_comparison(value=date_to)

        for note in notes:
            if language and note.frontmatter.language.lower() != language.lower().strip():
                continue

            if clean_tags:
                note_tags = [t.lower() for t in note.frontmatter.tags]
                if tag_mode == TagMatchMode.ALL:
                    if not all(t in note_tags for t in clean_tags):
                        continue
                else:
                    if not any(t in note_tags for t in clean_tags):
                        continue

            if norm_date_from or norm_date_to:
                note_date = self._normalize_date_comparison(value=note.frontmatter.id)
                if norm_date_from and note_date < norm_date_from:
                    continue
                if norm_date_to and note_date > norm_date_to:
                    continue

            results.append(note)

        return results

    # [Private Content Extraction & Matching Subroutines]

    def _extract_search_target_text(
        self,
        note: NoteDocument,
        block_target: SearchBlockTarget | None,
    ) -> str:
        if block_target == SearchBlockTarget.BODY_ONLY:
            return note.body

        if block_target == SearchBlockTarget.LINK_BLOCK_ONLY:
            return note.link_block_raw or ""

        if block_target == SearchBlockTarget.GLOSSARY_BLOCK_ONLY:
            return note.glossary_block_raw or ""

        return note.raw_content

    def _compile_query_pattern(
        self,
        query: str,
        is_regex: bool,
    ) -> re.Pattern[str]:
        if is_regex:
            try:
                return re.compile(query, re.IGNORECASE | re.MULTILINE)
            except re.error as exc:
                raise InvalidQueryError(
                    query=query,
                    reason=str(exc),
                    hint="Verify regular expression syntax or set is_regex=False to match literally.",
                ) from exc

        escaped = re.escape(query)
        return re.compile(escaped, re.IGNORECASE | re.MULTILINE)

    def _find_snippets(
        self,
        text: str,
        pattern: re.Pattern[str],
        max_snippets: int,
    ) -> list[SearchMatchSnippet]:
        snippets: list[SearchMatchSnippet] = []
        lines = text.splitlines()

        for line_idx, line in enumerate(lines, start=1):
            match = pattern.search(line)
            if match:
                trimmed_line = line[:MAX_SNIPPET_LINE_LENGTH]
                snippets.append(
                    SearchMatchSnippet(
                        line_number=line_idx,
                        text=trimmed_line,
                        match_start=match.start(),
                        match_end=min(match.end(), len(trimmed_line)),
                    ),
                )
                if len(snippets) >= max_snippets:
                    break

        return snippets

    def _normalize_date_comparison(self, value: str | None) -> str:
        if not value:
            return ""
        # Strip all non-digit characters to allow standard string comparison
        digits = "".join(ch for ch in value if ch.isdigit())
        # Pad to 14 digits if necessary
        return digits.ljust(14, "0")[:14]


__all__: Final[list[str]] = [
    "DEFAULT_SEARCH_LIMIT",
    "MAX_SNIPPETS_PER_NOTE",
    "MAX_SNIPPET_LINE_LENGTH",
    "SlipboxSearchEngine",
]
