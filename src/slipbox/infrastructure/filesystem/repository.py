"""Concrete filesystem repositories for Note and Canvas aggregates."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from slipbox.domain.enums import SupportedLanguage, VaultFolder
from slipbox.domain.models import (
    CanvasEdge,
    CanvasMap,
    CanvasNode,
    Note,
)
from slipbox.domain.value_objects import NoteId, Slug, Tag
from slipbox.infrastructure.config import SlipboxConfig
from slipbox.infrastructure.filesystem.atomic_io import (
    atomic_write,
    safe_resolve_relative_path,
)
from slipbox.infrastructure.parser.engine import AstEngine
from slipbox.infrastructure.parser.serializer import AstSerializer

NOTE_FOLDERS = (VaultFolder.INBOX, VaultFolder.NOTES, VaultFolder.ARCHIVE)


class FilesystemNoteRepository:
    """Filesystem repository implementing the NoteRepository port."""

    def __init__(
        self,
        config: SlipboxConfig,
        parser: AstEngine,
        serializer: AstSerializer,
    ) -> None:
        self._config = config
        self._parser = parser
        self._serializer = serializer

    def save(self, note: Note) -> None:
        """Atomically serializes and persists a note to its folder."""
        folder_dir = self._config.folder_dir(folder=note.folder)
        target_path = folder_dir / note.filename
        content = self._serializer.serialize(metadata=note.metadata, body=note.body)

        atomic_write(target_path=target_path, content=content)

    def move(self, note: Note, destination: VaultFolder) -> Note:
        """Atomically transfers a note to a new destination folder."""
        src_path = self._config.folder_dir(folder=note.folder) / note.filename
        dest_path = self._config.folder_dir(folder=destination) / note.filename

        content = self._serializer.serialize(metadata=note.metadata, body=note.body)
        atomic_write(target_path=dest_path, content=content)

        if src_path.exists() and src_path != dest_path:
            src_path.unlink()

        return Note(
            metadata=note.metadata,
            body=note.body,
            slug=note.slug,
            folder=destination,
        )

    def delete(self, note: Note) -> None:
        """Deletes a note file from its folder."""
        target_path = self._config.folder_dir(folder=note.folder) / note.filename
        if target_path.exists():
            target_path.unlink()

    def find_by_id(self, note_id: NoteId) -> Note | None:
        """Finds a note matching the 14-digit identifier in inbox, notes, or archive."""
        prefix = f"{note_id.value}."

        for folder in NOTE_FOLDERS:
            folder_path = self._config.folder_dir(folder=folder)
            if not folder_path.exists():
                continue

            for file_path in folder_path.glob(f"{prefix}*.md"):
                return self._read_note_file(file_path=file_path, folder=folder)

        return None

    def find_by_relative_path(self, relative_path: str) -> Note | None:
        """Finds a note at an exact vault-relative path."""
        try:
            full_path = safe_resolve_relative_path(
                vault_root=self._config.vault_root,
                relative_path=relative_path,
            )
        except ValueError:
            return None

        if not full_path.exists() or not full_path.is_file():
            return None

        # Determine folder from parent
        folder_name = full_path.parent.name
        try:
            folder = VaultFolder(folder_name)
        except ValueError:
            return None

        return self._read_note_file(file_path=full_path, folder=folder)

    def find_by_slug(self, slug: Slug) -> list[Note]:
        """Finds all notes across folders whose filename ends with .slug.md."""
        pattern = f"*.{slug.value}.md"
        matches: list[Note] = []

        for folder in NOTE_FOLDERS:
            folder_path = self._config.folder_dir(folder=folder)
            if not folder_path.exists():
                continue

            for file_path in folder_path.glob(pattern):
                note = self._read_note_file(file_path=file_path, folder=folder)
                if note:
                    matches.append(note)

        return matches

    def note_exists(self, target: str) -> bool:
        """Checks if a target slug or YYYYMMDDHHMMSS.slug exists as a note file."""
        clean_target = target.strip().removesuffix(".md")

        return any(self._folder_contains_target(folder_path=self._config.folder_dir(folder=folder), clean_target=clean_target) for folder in NOTE_FOLDERS)

    def _folder_contains_target(self, folder_path: Path, clean_target: str) -> bool:
        if not folder_path.exists():
            return False

        if (folder_path / f"{clean_target}.md").exists():
            return True

        if len(clean_target) == 14 and clean_target.isdigit() and any(folder_path.glob(f"{clean_target}.*.md")):
            return True

        return any(folder_path.glob(f"*.{clean_target}.md"))

    def list_all(self, folder: VaultFolder | None = None) -> list[Note]:
        """Lists all notes in the specified folder or across all note folders."""
        folders = [folder] if folder else NOTE_FOLDERS
        notes: list[Note] = []

        for fld in folders:
            folder_path = self._config.folder_dir(folder=fld)
            if not folder_path.exists():
                continue

            for file_path in folder_path.glob("*.md"):
                note = self._read_note_file(file_path=file_path, folder=fld)
                if note:
                    notes.append(note)

        return notes

    def _read_note_file(self, file_path: Path, folder: VaultFolder) -> Note | None:
        """Reads, parses, and reconstructs a Note aggregate from disk."""
        try:
            raw_content = file_path.read_text(encoding="utf-8")
            metadata, body = self._parser.parse(raw_content=raw_content)

            # Derive slug from filename: {id}.{slug}.md
            name = file_path.stem
            if "." in name:
                slug_part = name.split(".", maxsplit=1)[1]
            else:
                slug_part = metadata.title

            slug = Slug.create(raw=slug_part)

            return Note(
                metadata=metadata,
                body=body,
                slug=slug,
                folder=folder,
            )
        except (OSError, ValueError, KeyError):
            return None


class FilesystemCanvasRepository:
    """Filesystem repository for Obsidian JSON Canvas 1.0 maps."""

    def __init__(self, config: SlipboxConfig) -> None:
        self._config = config

    def save(self, canvas: CanvasMap) -> None:
        """Persists a canvas map to maps/slug.canvas."""
        target_path = self._config.maps_dir / canvas.filename
        raw_dict = {
            "nodes": [
                {
                    "id": n.id,
                    "type": n.type,
                    "text": n.text,
                    "file": n.file,
                    "x": n.x,
                    "y": n.y,
                    "width": n.width,
                    "height": n.height,
                    "color": n.color,
                }
                for n in canvas.nodes
            ],
            "edges": [
                {
                    "id": e.id,
                    "fromNode": e.from_node,
                    "toNode": e.to_node,
                    "label": e.label,
                }
                for e in canvas.edges
            ],
            "metadata": {
                "title": canvas.title,
                "language": canvas.language.value,
                "tags": [t.value for t in canvas.tags],
            },
        }
        content = json.dumps(raw_dict, indent=2, ensure_ascii=False)
        atomic_write(target_path=target_path, content=content)

    def find_by_slug(self, slug: Slug) -> CanvasMap | None:
        """Loads a canvas map from maps/[id.]slug.canvas."""
        if not self._config.maps_dir.exists():
            return None

        direct_path = self._config.maps_dir / f"{slug.value}.canvas"
        if direct_path.exists():
            return self._read_canvas_file(file_path=direct_path, slug=slug)

        prefixed_matches = list(self._config.maps_dir.glob(f"*.{slug.value}.canvas"))
        if prefixed_matches:
            return self._read_canvas_file(file_path=prefixed_matches[0], slug=slug)

        return None

    def list_all(self) -> list[CanvasMap]:
        """Lists all canvas maps stored in maps/."""
        if not self._config.maps_dir.exists():
            return []

        results: list[CanvasMap] = []
        for file_path in self._config.maps_dir.glob("*.canvas"):
            canvas = self._read_canvas_file(file_path=file_path)
            if canvas:
                results.append(canvas)

        return results

    def _extract_canvas_id_and_slug(self, file_path: Path) -> tuple[NoteId | None, Slug]:
        stem = file_path.stem
        if "." in stem:
            prefix, rest = stem.split(".", 1)
            if len(prefix) == 14 and prefix.isdigit():
                return NoteId(value=prefix), Slug.create(raw=rest)
        return None, Slug.create(raw=stem)

    def _read_canvas_file(self, file_path: Path, slug: Slug | None = None) -> CanvasMap | None:
        try:
            content = file_path.read_text(encoding="utf-8")
            data = json.loads(content)

            canvas_id, derived_slug = self._extract_canvas_id_and_slug(file_path=file_path)
            final_slug = slug or derived_slug

            meta = data.get("metadata", {})
            title = meta.get("title", final_slug.value)
            language = SupportedLanguage(meta.get("language", "pt"))
            raw_tags = meta.get("tags", [])
            tag_list = raw_tags if isinstance(raw_tags, list) else [raw_tags]
            tags = [t for raw_t in tag_list if (t := Tag.create(raw=str(raw_t))) is not None]

            nodes = self._parse_canvas_nodes(raw_nodes=data.get("nodes", []))
            edges = self._parse_canvas_edges(raw_edges=data.get("edges", []))

            return CanvasMap(
                title=title,
                slug=final_slug,
                nodes=nodes,
                edges=edges,
                language=language,
                tags=tags,
                id=canvas_id,
            )
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            return None

    def _parse_canvas_nodes(self, raw_nodes: list[dict[str, Any]]) -> list[CanvasNode]:
        return [
            CanvasNode(
                id=n["id"],
                type=n["type"],
                text=n.get("text"),
                file=n.get("file"),
                x=n.get("x", 0),
                y=n.get("y", 0),
                width=n.get("width", 250),
                height=n.get("height", 150),
                color=n.get("color"),
            )
            for n in raw_nodes
            if "id" in n and "type" in n
        ]

    def _parse_canvas_edges(self, raw_edges: list[dict[str, Any]]) -> list[CanvasEdge]:
        return [
            CanvasEdge(
                id=e["id"],
                from_node=e["fromNode"],
                to_node=e["toNode"],
                label=e.get("label"),
            )
            for e in raw_edges
            if "id" in e and "fromNode" in e and "toNode" in e
        ]
