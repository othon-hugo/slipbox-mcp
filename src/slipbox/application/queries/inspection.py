"""Inspection queries for notes and canvas maps."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from slipbox.application.dtos import NoteDTO, ToolResult, resolve_note_identifier
from slipbox.domain.value_objects import Slug

if TYPE_CHECKING:
    from slipbox.domain.models import Note
    from slipbox.domain.repositories import CanvasRepository, NoteRepository


class ReadNoteUseCase:
    """Use case for reading the full contents of a note."""

    def __init__(self, note_repository: NoteRepository) -> None:
        self._note_repository = note_repository

    def execute(self, identifier: str) -> ToolResult:
        try:
            note = resolve_note_identifier(
                identifier=identifier,
                repository=self._note_repository,
            )
        except ValueError as exc:
            return ToolResult(
                success=False,
                actionable_hint=str(exc),
            )

        dto = NoteDTO.from_model(note=note)
        return ToolResult(
            success=True,
            data=dto.model_dump(),
        )


class InspectNoteUseCase:
    """Use case for granular structural inspection of note sections."""

    def __init__(self, note_repository: NoteRepository) -> None:
        self._note_repository = note_repository

    def execute(
        self,
        identifier: str,
        fields: list[str] | None = None,
        section_heading: str | None = None,
        body_preview_chars: int | None = None,
    ) -> ToolResult:
        try:
            note = resolve_note_identifier(
                identifier=identifier,
                repository=self._note_repository,
            )
        except ValueError as exc:
            return ToolResult(
                success=False,
                actionable_hint=str(exc),
            )

        requested = set(fields) if fields else ({"section"} if section_heading else {"summary"})
        data = self._collect_inspected_fields(note=note, requested=requested)
        if section_heading:
            data["section"] = self._extract_section(prose=note.body.prose, target_heading=section_heading)
        if body_preview_chars is not None and body_preview_chars > 0:
            data["body_preview"] = note.body.prose[:body_preview_chars]

        return ToolResult(
            success=True,
            data=data,
        )

    def _collect_inspected_fields(
        self,
        note: Note,
        requested: set[str],
    ) -> dict[str, Any]:
        """Gathers the requested structural sections of the note."""
        data: dict[str, Any] = {}

        field_extractors: dict[str, Any] = {
            "headings": lambda: self._extract_headings(note=note),
            "frontmatter": lambda: {
                "id": note.metadata.id.value,
                "title": note.metadata.title,
                "abstract": (note.metadata.abstract.value if note.metadata.abstract else None),
                "date": note.metadata.date.value,
                "language": note.metadata.language.value,
                "tags": [t.value for t in note.metadata.tags],
                "alias": note.metadata.alias,
            },
            "abstract": lambda: note.metadata.abstract.value if note.metadata.abstract else None,
            "body": lambda: note.body.prose,
            "prose": lambda: note.body.prose,
            "raw_text": lambda: note.body.raw_text,
            "links": lambda: [{"target": e.target.raw, "description": e.description} for e in note.body.link_entries],
            "link_block": lambda: [{"target": e.target.raw, "description": e.description} for e in note.body.link_entries],
            "glossary": lambda: [{"term": e.term.raw, "definition": e.definition} for e in note.body.glossary_entries],
            "glossary_block": lambda: [{"term": e.term.raw, "definition": e.definition} for e in note.body.glossary_entries],
            "backmatter": lambda: {
                "links": [{"target": e.target.raw, "description": e.description} for e in note.body.link_entries],
                "glossary": [{"term": e.term.raw, "definition": e.definition} for e in note.body.glossary_entries],
            },
            "tags": lambda: [t.value for t in note.metadata.tags],
            "aliases": lambda: note.metadata.alias,
            "summary": lambda: {
                "id": note.metadata.id.value,
                "slug": note.slug.value,
                "title": note.metadata.title,
                "folder": note.folder.value,
                "relative_path": note.relative_path,
                "word_count": len(note.body.prose.split()),
                "links_count": len(note.body.link_entries),
                "glossary_count": len(note.body.glossary_entries),
            },
        }

        for field_name, extractor in field_extractors.items():
            if field_name in requested:
                data[field_name] = extractor()

        return data

    def _extract_headings(self, note: Note) -> list[dict[str, Any]]:
        """Extracts markdown headings from body prose."""
        headings: list[dict[str, Any]] = []
        heading_pattern = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)
        for match in heading_pattern.finditer(note.body.prose):
            level = len(match.group(1))
            title = match.group(2).strip()
            headings.append({"level": level, "title": title})
        return headings

    def _extract_section(self, prose: str, target_heading: str) -> str | None:
        """Extracts only the content under a specific Markdown heading."""
        lines = prose.splitlines()
        normalized = target_heading.lstrip("#").strip().lower()
        heading_re = re.compile(r"^(#{1,6})\s+(.+)$")
        start_idx, target_level = self._find_section_start(lines=lines, normalized=normalized, heading_re=heading_re)
        if start_idx is None:
            return None
        end_idx = self._find_section_end(lines=lines, start_idx=start_idx + 1, target_level=target_level, heading_re=heading_re)
        return "\n".join(lines[start_idx:end_idx]).strip()

    def _find_section_start(
        self,
        lines: list[str],
        normalized: str,
        heading_re: re.Pattern[str],
    ) -> tuple[int | None, int]:
        in_fence = False
        for idx, line in enumerate(lines):
            stripped = line.strip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_fence = not in_fence
                continue
            if not in_fence and (match := heading_re.match(stripped)) is not None and match.group(2).strip().lower() == normalized:
                return idx, len(match.group(1))
        return None, 0

    def _find_section_end(
        self,
        lines: list[str],
        start_idx: int,
        target_level: int,
        heading_re: re.Pattern[str],
    ) -> int:
        in_fence = False
        for idx in range(start_idx, len(lines)):
            stripped = lines[idx].strip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_fence = not in_fence
                continue
            if not in_fence and (match := heading_re.match(stripped)) is not None and len(match.group(1)) <= target_level:
                return idx
        return len(lines)


class ReadCanvasUseCase:
    """Use case for reading an Obsidian Canvas map."""

    def __init__(self, canvas_repository: CanvasRepository) -> None:
        self._canvas_repository = canvas_repository

    def execute(self, name: str) -> ToolResult:
        try:
            slug = Slug.create(raw=name.removesuffix(".canvas"))
        except ValueError as err:
            return ToolResult(
                success=False,
                error=f"Invalid canvas identifier: {err}",
            )

        canvas = self._canvas_repository.find_by_slug(slug=slug)
        if canvas is None:
            return ToolResult(
                success=False,
                error=f"Canvas not found for slug: {slug.value}",
            )

        return ToolResult(
            success=True,
            data={
                "slug": canvas.slug.value,
                "title": canvas.title,
                "relative_path": canvas.relative_path,
                "language": canvas.language.value,
                "tags": [t.value for t in canvas.tags],
                "nodes": [
                    {
                        "id": node.id,
                        "type": node.type,
                        "text": node.text,
                        "file": node.file,
                        "x": node.x,
                        "y": node.y,
                        "width": node.width,
                        "height": node.height,
                        "color": node.color,
                    }
                    for node in canvas.nodes
                ],
                "edges": [
                    {
                        "id": edge.id,
                        "from_node": edge.from_node,
                        "to_node": edge.to_node,
                        "label": edge.label,
                    }
                    for edge in canvas.edges
                ],
            },
        )
