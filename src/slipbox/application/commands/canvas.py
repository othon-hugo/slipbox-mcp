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
            canvas_slug = Slug.create(raw=slug) if slug else Slug.create(raw=title)
        except ValueError as err:
            return ToolResult(
                success=False,
                error=f"Invalid canvas slug: {err}",
            )

        existing = self._canvas_repository.find_by_slug(slug=canvas_slug)
        if existing is not None:
            return ToolResult(
                success=False,
                error=f"Canvas map already exists with slug: {canvas_slug.value}",
            )

        parsed_nodes: list[CanvasNode] = []
        if nodes:
            for n in nodes:
                node_id = str(n.get("id", ""))
                node_type = str(n.get("type", "text"))
                if not node_id:
                    return ToolResult(
                        success=False,
                        error="Canvas node missing required 'id' field.",
                    )
                parsed_nodes.append(
                    CanvasNode(
                        id=node_id,
                        type=node_type,
                        text=n.get("text"),
                        file=n.get("file"),
                        x=int(n.get("x", 0)),
                        y=int(n.get("y", 0)),
                        width=int(n.get("width", 250)),
                        height=int(n.get("height", 150)),
                        color=n.get("color"),
                    )
                )

        parsed_edges: list[CanvasEdge] = []
        if edges:
            for e in edges:
                edge_id = str(e.get("id", ""))
                from_node = str(e.get("from_node", e.get("fromNode", "")))
                to_node = str(e.get("to_node", e.get("toNode", "")))
                if not edge_id or not from_node or not to_node:
                    return ToolResult(
                        success=False,
                        error="Canvas edge missing required fields ('id', 'from_node', 'to_node').",
                    )
                parsed_edges.append(
                    CanvasEdge(
                        id=edge_id,
                        from_node=from_node,
                        to_node=to_node,
                        label=e.get("label"),
                    )
                )

        parsed_tags: list[Tag] = []
        if tags:
            for t in tags:
                try:
                    parsed_tags.append(Tag(value=t.strip()))
                except ValueError as err:
                    return ToolResult(
                        success=False,
                        error=f"Invalid tag format: {err}",
                    )

        try:
            lang_enum = SupportedLanguage(language.lower().strip())
        except ValueError:
            return ToolResult(
                success=False,
                error=f"Unsupported language: {language}",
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
