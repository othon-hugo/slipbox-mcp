"""Use cases for canvas maps management."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from slipbox.application.dtos import ToolResult
from slipbox.domain.enums import SupportedLanguage
from slipbox.domain.models import CanvasEdge, CanvasMap, CanvasNode
from slipbox.domain.value_objects import Slug, Tag

if TYPE_CHECKING:
    from slipbox.domain.repositories import CanvasRepository
    from slipbox.infrastructure.database.projector import SQLiteEventProjector


class CreateCanvasUseCase:
    """Use case for creating a new Obsidian JSON Canvas map."""

    def __init__(
        self,
        canvas_repository: CanvasRepository,
        projector: SQLiteEventProjector | None = None,
    ) -> None:
        self._canvas_repository = canvas_repository
        self._projector = projector

    def execute(
        self,
        title: str,
        slug: str | None = None,
        nodes: list[dict[str, Any]] | None = None,
        edges: list[dict[str, Any]] | None = None,
        tags: list[str] | None = None,
        language: str = "pt",
    ) -> ToolResult:
        if not title.strip():
            return ToolResult(
                success=False,
                error="Canvas title cannot be empty.",
            )

        try:
            canvas_slug = self._resolve_slug(title=title, slug=slug)
            parsed_nodes = self._parse_nodes(raw_nodes=nodes)
            parsed_edges = self._parse_edges(raw_edges=edges)
            parsed_tags = self._parse_tags(raw_tags=tags)
            lang_enum = self._resolve_language(language=language)
        except ValueError as err:
            return ToolResult(success=False, error=str(err))

        existing = self._canvas_repository.find_by_slug(slug=canvas_slug)
        if existing is not None:
            return ToolResult(
                success=False,
                error=f"Canvas map already exists with slug: {canvas_slug.value}",
            )

        canvas = CanvasMap(
            title=title.strip(),
            slug=canvas_slug,
            nodes=parsed_nodes,
            edges=parsed_edges,
            language=lang_enum,
            tags=parsed_tags,
        )

        self._canvas_repository.save(canvas=canvas)
        if self._projector is not None:
            self._projector.project_canvas(canvas=canvas)

        return ToolResult(
            success=True,
            data={
                "slug": canvas.slug.value,
                "title": canvas.title,
                "relative_path": canvas.relative_path,
                "nodes_count": len(canvas.nodes),
                "edges_count": len(canvas.edges),
            },
        )

    def _resolve_slug(self, title: str, slug: str | None) -> Slug:
        try:
            return Slug.create(raw=slug) if slug else Slug.create(raw=title)
        except ValueError as err:
            raise ValueError(f"Invalid canvas slug: {err}") from err

    def _parse_nodes(self, raw_nodes: list[dict[str, Any]] | None) -> list[CanvasNode]:
        if not raw_nodes:
            return []
        return [self._parse_single_node(n) for n in raw_nodes]

    def _parse_single_node(self, node_data: dict[str, Any]) -> CanvasNode:
        node_id = str(node_data.get("id", ""))
        if not node_id:
            raise ValueError("Canvas node missing required 'id' field.")

        return CanvasNode(
            id=node_id,
            type=str(node_data.get("type", "text")),
            text=node_data.get("text"),
            file=node_data.get("file"),
            x=int(node_data.get("x", 0)),
            y=int(node_data.get("y", 0)),
            width=int(node_data.get("width", 250)),
            height=int(node_data.get("height", 150)),
            color=node_data.get("color"),
        )

    def _parse_edges(self, raw_edges: list[dict[str, Any]] | None) -> list[CanvasEdge]:
        if not raw_edges:
            return []
        return [self._parse_single_edge(e) for e in raw_edges]

    def _parse_single_edge(self, edge_data: dict[str, Any]) -> CanvasEdge:
        edge_id = str(edge_data.get("id", ""))
        from_node = str(edge_data.get("from_node", edge_data.get("fromNode", "")))
        to_node = str(edge_data.get("to_node", edge_data.get("toNode", "")))
        if not edge_id or not from_node or not to_node:
            raise ValueError("Canvas edge missing required fields ('id', 'from_node', 'to_node').")

        return CanvasEdge(
            id=edge_id,
            from_node=from_node,
            to_node=to_node,
            label=edge_data.get("label"),
        )

    def _parse_tags(self, raw_tags: list[str] | None) -> list[Tag]:
        if not raw_tags:
            return []
        parsed: list[Tag] = []
        for t in raw_tags:
            try:
                parsed.append(Tag(value=t.strip()))
            except ValueError as err:
                raise ValueError(f"Invalid tag format: {err}") from err
        return parsed

    def _resolve_language(self, language: str) -> SupportedLanguage:
        try:
            return SupportedLanguage(language.lower().strip())
        except ValueError as err:
            raise ValueError(f"Unsupported language: {language}") from err
