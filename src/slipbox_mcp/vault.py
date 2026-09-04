"""
Vault management and file operations for Slipbox knowledge bases.
Coordinates loading, creation, modification, and promotion of notes across folders.
"""

import json
import logging
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Final

from slipbox_mcp.config import (
    FOLDER_INBOX,
    FOLDER_MAPS,
    FOLDER_NOTES,
    SlipboxConfig,
)
from slipbox_mcp.models import (
    CanvasDocument,
    CanvasEdge,
    CanvasNode,
    CreateCanvasInput,
    CreateNoteInput,
    LinkNotesInput,
    NoteDocument,
    NoteFolder,
    NoteFrontmatter,
    TagCount,
    UnlinkNotesInput,
    VaultStats,
)
from slipbox_mcp.parser import (
    parse_note_content,
    serialize_note,
)
from slipbox_mcp.validator import (
    build_filename,
    generate_slug,
    generate_timestamp_and_date,
    is_valid_timestamp_id,
    validate_frontmatter,
    validate_permanent_note_integrity,
)

# [Constants & Invariants]

VALID_NOTE_EXTENSIONS: Final[tuple[str, ...]] = (".md", ".markdown")
DEFAULT_LANGUAGE: Final[str] = "pt"

logger = logging.getLogger("slipbox_mcp.vault")


def _insert_link_into_content(content: str, block_type: str, new_line: str) -> str:
    """Inserts a markdown link bullet into the specified backmatter block."""
    pattern = re.compile(
        rf"(%%\s*{re.escape(block_type)}\b[^\n]*\n)(.*?)(\n\s*%%|%%)",
        re.DOTALL,
    )
    match = pattern.search(content)
    if not match:
        stripped = content.rstrip()
        return f"{stripped}\n\n%% {block_type}\n{new_line}\n%%\n"

    header = match.group(1)
    inner = match.group(2).strip()

    if new_line in inner:
        return content

    if inner:
        new_inner = f"{inner}\n{new_line}"
    else:
        new_inner = new_line

    start, end = match.span()
    return content[:start] + f"{header}{new_inner}\n%%" + content[end:]


def _remove_link_from_content(
    content: str,
    block_type: str,
    target_patterns: list[str],
) -> str:
    """Removes any link line referencing the given target patterns from a block."""
    pattern = re.compile(
        rf"(%%\s*{re.escape(block_type)}\b[^\n]*\n)(.*?)(\n\s*%%|%%)",
        re.DOTALL,
    )
    match = pattern.search(content)
    if not match:
        return content

    header = match.group(1)
    inner = match.group(2)
    lines = inner.splitlines()
    new_lines: list[str] = []

    for line in lines:
        should_remove = False
        for tp in target_patterns:
            if not tp:
                continue
            if f"[[{tp}]]" in line or f"[[{tp}:" in line or f"[[{tp}|" in line:
                should_remove = True
                break
        if not should_remove:
            new_lines.append(line)

    start, end = match.span()
    new_inner = "\n".join(new_lines).strip()
    if new_inner:
        replacement = f"{header}{new_inner}\n%%"
    else:
        replacement = f"%% {block_type}\n%%"

    return content[:start] + replacement + content[end:]


# [Domain Class]


class SlipboxVault:
    """Provides high-level repository operations over the Slipbox filesystem."""

    def __init__(self, config: SlipboxConfig) -> None:
        self._config: SlipboxConfig = config
        self._config.ensure_directories_exist()

        # [In-Memory Cache & Indices]
        self._cache: dict[Path, tuple[int, NoteDocument]] = {}
        self._canvas_cache: dict[Path, dict[str, Any]] = {}
        self._id_map: dict[str, NoteDocument] = {}
        self._path_map: dict[str, NoteDocument] = {}
        self._incoming_links: dict[str, set[str]] = {}
        self._target_to_note_id: dict[str, str] = {}
        self._tag_counter: Counter[str] = Counter()
        self._language_counter: Counter[str] = Counter()
        self._orphan_ids: set[str] = set()
        self._indices_built: bool = False

    @property
    def config(self) -> SlipboxConfig:
        """The configuration settings for this vault."""
        return self._config

    @property
    def incoming_links(self) -> dict[str, set[str]]:
        """Index of incoming backlinks mapped to source note IDs."""
        self.sync_index()
        return self._incoming_links

    @property
    def orphan_ids(self) -> set[str]:
        """Set of note IDs identified as orphans (no in/out connections)."""
        self.sync_index()
        return self._orphan_ids

    # [Index Synchronization & Invalidation]

    def sync_index(self, force: bool = False) -> None:
        """Incrementally syncs the in-memory cache with the filesystem based on mtime."""
        target_dirs = self._resolve_target_directories(folder=NoteFolder.ALL)
        existing_paths: set[Path] = set()
        modified = False

        for folder_name, dir_path in target_dirs:
            if not dir_path.exists():
                continue

            for file_path in dir_path.glob("*.md"):
                if file_path.name.startswith("."):
                    continue

                resolved_path = file_path.resolve()
                existing_paths.add(resolved_path)

                try:
                    stat_result = file_path.stat()
                    mtime_ns = stat_result.st_mtime_ns
                except OSError:
                    continue

                cached_entry = self._cache.get(resolved_path)
                if not force and cached_entry is not None and cached_entry[0] == mtime_ns:
                    continue

                try:
                    content = file_path.read_text(encoding="utf-8")
                    doc = parse_note_content(
                        content=content,
                        file_path=file_path,
                        folder=folder_name,
                    )
                    doc.validation_errors = validate_frontmatter(
                        frontmatter=doc.frontmatter,
                    )
                    doc.is_valid_zettelkasten = len(doc.validation_errors) == 0
                    self._cache[resolved_path] = (mtime_ns, doc)
                    modified = True
                except (OSError, ValueError, UnicodeDecodeError) as exc:
                    logger.debug(
                        "Skipping unreadable or malformed note '%s': %s",
                        file_path,
                        exc,
                    )

        # Evict deleted files from cache
        removed_paths = set(self._cache.keys()) - existing_paths
        if removed_paths:
            for p in removed_paths:
                self._cache.pop(p, None)
            modified = True

        # Scan maps for .canvas files
        if self._config.maps_path.exists():
            existing_canvas: set[Path] = set()
            for canvas_file in self._config.maps_path.glob("*.canvas"):
                if canvas_file.name.startswith("."):
                    continue
                res_cp = canvas_file.resolve()
                existing_canvas.add(res_cp)
                match = re.match(r"^(\d{14})\.(.+)\.canvas$", canvas_file.name)
                c_id = match.group(1) if match else canvas_file.stem
                c_title = match.group(2).replace("-", " ") if match else canvas_file.stem
                self._canvas_cache[res_cp] = {
                    "id": c_id,
                    "title": c_title,
                    "relative_path": str(canvas_file.relative_to(self._config.root_path)),
                    "file_path": str(res_cp),
                }

            removed_canvas = set(self._canvas_cache.keys()) - existing_canvas
            for cp in removed_canvas:
                self._canvas_cache.pop(cp, None)

        if modified or not self._indices_built:
            self._rebuild_indices()

    def _rebuild_indices(self) -> None:
        """Rebuilds lookup maps, backlinks, and aggregate metrics in O(N) time."""
        self._id_map.clear()
        self._path_map.clear()
        self._incoming_links.clear()
        self._target_to_note_id.clear()
        self._tag_counter.clear()
        self._language_counter.clear()
        self._orphan_ids.clear()

        all_notes = [doc for _, doc in self._cache.values()]

        # 1. Register all notes and their identifier aliases
        for note in all_notes:
            if note.id:
                self._id_map[note.id] = note
                self._target_to_note_id[note.id] = note.id
                self._incoming_links.setdefault(note.id, set())

            # Map relative path, filename, and stem
            rel_p = note.relative_path
            p_obj = Path(rel_p)
            self._path_map[rel_p] = note
            self._path_map[p_obj.name] = note
            self._path_map[p_obj.stem] = note

            self._target_to_note_id[rel_p] = note.id
            self._target_to_note_id[p_obj.name] = note.id
            self._target_to_note_id[p_obj.stem] = note.id

            if note.frontmatter.title:
                self._path_map[note.frontmatter.title] = note
                self._path_map[note.frontmatter.title.lower()] = note
                self._target_to_note_id[note.frontmatter.title] = note.id
                self._target_to_note_id[note.frontmatter.title.lower()] = note.id

            for alias in note.frontmatter.alias:
                if alias:
                    self._path_map[alias] = note
                    self._path_map[alias.lower()] = note
                    self._target_to_note_id[alias] = note.id
                    self._target_to_note_id[alias.lower()] = note.id

            if note.frontmatter.language:
                self._language_counter[note.frontmatter.language] += 1

            for tag in note.frontmatter.tags:
                if tag:
                    self._tag_counter[tag] += 1

        # 2. Build incoming backlinks in a single O(N * L) pass
        for note in all_notes:
            for link in note.wikilinks:
                cleaned_link = link.strip().removesuffix(".md")
                # Direct target indexing for raw links
                self._incoming_links.setdefault(link, set()).add(note.id)
                self._incoming_links.setdefault(cleaned_link, set()).add(note.id)
                self._incoming_links.setdefault(cleaned_link.lower(), set()).add(note.id)

                target_id = (
                    self._target_to_note_id.get(link)
                    or self._target_to_note_id.get(cleaned_link)
                    or self._target_to_note_id.get(cleaned_link.lower())
                )
                if target_id:
                    self._incoming_links.setdefault(target_id, set()).add(note.id)

        # 3. Compute orphans in O(N)
        for note in all_notes:
            has_outgoing = len(note.wikilinks) > 0
            incoming_set = self._incoming_links.get(note.id, set())
            has_incoming = len(incoming_set) > 0
            if not has_outgoing and not has_incoming:
                self._orphan_ids.add(note.id)

        self._indices_built = True

    # [Public Query Methods]

    def load_all_notes(
        self,
        folder: NoteFolder | str = NoteFolder.ALL,
    ) -> list[NoteDocument]:
        """Returns all cached notes matching the folder filter, syncing if needed."""
        self.sync_index()
        folder_str = (
            folder.value if isinstance(folder, NoteFolder) else str(folder).lower()
        )

        if folder_str == NoteFolder.ALL.value or folder_str == "all":
            return [doc for _, doc in self._cache.values()]

        return [doc for _, doc in self._cache.values() if doc.folder == folder_str]

    def get_note(self, identifier: str) -> NoteDocument | None:
        """Finds a note by timestamp ID, relative path, filename, title, or alias in O(1)."""
        cleaned = identifier.strip()
        cleaned_no_ext = cleaned.removesuffix(".md")

        # Fast dictionary lookup
        if cleaned in self._path_map:
            return self._path_map[cleaned]
        if cleaned_no_ext in self._id_map:
            return self._id_map[cleaned_no_ext]
        if cleaned_no_ext in self._path_map:
            return self._path_map[cleaned_no_ext]
        if cleaned.lower() in self._path_map:
            return self._path_map[cleaned.lower()]
        if cleaned_no_ext.lower() in self._path_map:
            return self._path_map[cleaned_no_ext.lower()]

        # Direct path check on disk
        direct_path = self._config.root_path / identifier
        if direct_path.is_file():
            self.sync_index()
            try:
                rel_str = str(direct_path.relative_to(self._config.root_path))
                if rel_str in self._path_map:
                    return self._path_map[rel_str]
            except ValueError:
                pass

        # Targeted search for */<id>.*.md without scanning full vault if not found
        if is_valid_timestamp_id(cleaned_no_ext):
            for target_dir in (self._config.notes_path, self._config.inbox_path, self._config.maps_path):
                if target_dir.exists():
                    matches = list(target_dir.glob(f"{cleaned_no_ext}*.md"))
                    if matches:
                        self.sync_index()
                        return self._id_map.get(cleaned_no_ext)

        # Full sync fallback
        self.sync_index()
        return (
            self._path_map.get(cleaned)
            or self._id_map.get(cleaned_no_ext)
            or self._path_map.get(cleaned_no_ext)
            or self._path_map.get(cleaned.lower())
            or self._path_map.get(cleaned_no_ext.lower())
        )

    # [Public Mutation Methods]

    def create_note(self, payload: CreateNoteInput) -> tuple[NoteDocument, str]:
        """Creates a new note strictly targeting inbox/ with auto-generated ID and slug."""
        dest_folder = FOLDER_INBOX
        target_dir = self._config.inbox_path
        target_dir.mkdir(parents=True, exist_ok=True)

        note_id, date_str = generate_timestamp_and_date()
        note_slug = generate_slug(text=payload.title)
        filename = build_filename(timestamp_id=note_id, slug=note_slug)
        target_file = target_dir / filename

        while target_file.exists():
            note_id, date_str = generate_timestamp_and_date()
            filename = build_filename(timestamp_id=note_id, slug=note_slug)
            target_file = target_dir / filename

        frontmatter = NoteFrontmatter(
            id=note_id,
            title=payload.title.strip(),
            date=date_str,
            language=payload.language or DEFAULT_LANGUAGE,
            tags=payload.tags or [],
            alias=payload.alias or [],
        )

        serialized_content = serialize_note(
            frontmatter=frontmatter,
            title=payload.title.strip(),
            subtitle=payload.subtitle.strip() if payload.subtitle else None,
            body=payload.body,
            link_block=payload.link_block,
            glossary_block=payload.glossary_block,
        )

        target_file.write_text(serialized_content, encoding="utf-8")

        # Sync cache to update indices immediately
        self.sync_index()

        rel_path = str(target_file.relative_to(self._config.root_path))
        doc = self.get_note(identifier=rel_path)
        if doc is None:
            doc = parse_note_content(
                content=serialized_content,
                file_path=target_file,
                folder=dest_folder,
            )

        return doc, rel_path

    def link_notes(self, payload: LinkNotesInput) -> NoteDocument:
        """Links a source note to a target note or concept placeholder."""
        if payload.block_type not in ("link-block", "glossary-block"):
            raise ValueError(
                f"Invalid block_type '{payload.block_type}'. Must be 'link-block' or 'glossary-block'."
            )

        source_doc = self.get_note(identifier=payload.source_id_or_path)
        if source_doc is None:
            raise FileNotFoundError(
                f"Source note '{payload.source_id_or_path}' not found.",
            )

        target_doc = self.get_note(identifier=payload.target_slug_or_id)
        if target_doc is not None:
            target_ref = f"{target_doc.id}.{target_doc.slug}"
        else:
            # Concept placeholder
            target_ref = payload.target_slug_or_id.strip()
            if target_ref.startswith("[[") and target_ref.endswith("]]"):
                target_ref = target_ref[2:-2].strip()

        desc = payload.description.strip()
        link_line = f"- [[{target_ref}]]: {desc}" if desc else f"- [[{target_ref}]]"

        source_path = Path(source_doc.absolute_path)
        content = source_path.read_text(encoding="utf-8")
        updated_content = _insert_link_into_content(
            content=content,
            block_type=payload.block_type,
            new_line=link_line,
        )
        source_path.write_text(updated_content, encoding="utf-8")

        if payload.bidirectional and target_doc is not None:
            source_ref = f"{source_doc.id}.{source_doc.slug}"
            rev_line = f"- [[{source_ref}]]: {desc}" if desc else f"- [[{source_ref}]]"
            target_path = Path(target_doc.absolute_path)
            target_content = target_path.read_text(encoding="utf-8")
            updated_target = _insert_link_into_content(
                content=target_content,
                block_type=payload.block_type,
                new_line=rev_line,
            )
            target_path.write_text(updated_target, encoding="utf-8")

        self.sync_index()
        updated_source = self.get_note(identifier=source_doc.id)
        return updated_source or source_doc

    def unlink_notes(self, payload: UnlinkNotesInput) -> NoteDocument:
        """Removes a link to a target note or concept placeholder."""
        if payload.block_type not in ("link-block", "glossary-block"):
            raise ValueError(
                f"Invalid block_type '{payload.block_type}'. Must be 'link-block' or 'glossary-block'."
            )

        source_doc = self.get_note(identifier=payload.source_id_or_path)
        if source_doc is None:
            raise FileNotFoundError(
                f"Source note '{payload.source_id_or_path}' not found.",
            )

        target_doc = self.get_note(identifier=payload.target_slug_or_id)
        clean_target = payload.target_slug_or_id.strip()
        if clean_target.startswith("[[") and clean_target.endswith("]]"):
            clean_target = clean_target[2:-2].strip()

        target_patterns = [clean_target]
        if target_doc is not None:
            target_patterns.extend([
                target_doc.id,
                target_doc.slug,
                f"{target_doc.id}.{target_doc.slug}",
                target_doc.frontmatter.title,
            ])

        source_path = Path(source_doc.absolute_path)
        content = source_path.read_text(encoding="utf-8")
        updated_content = _remove_link_from_content(
            content=content,
            block_type=payload.block_type,
            target_patterns=target_patterns,
        )
        source_path.write_text(updated_content, encoding="utf-8")

        if payload.bidirectional and target_doc is not None:
            source_patterns = [
                source_doc.id,
                source_doc.slug,
                f"{source_doc.id}.{source_doc.slug}",
                source_doc.frontmatter.title,
            ]
            target_path = Path(target_doc.absolute_path)
            target_content = target_path.read_text(encoding="utf-8")
            updated_target = _remove_link_from_content(
                content=target_content,
                block_type=payload.block_type,
                target_patterns=source_patterns,
            )
            target_path.write_text(updated_target, encoding="utf-8")

        self.sync_index()
        updated_source = self.get_note(identifier=source_doc.id)
        return updated_source or source_doc

    def promote_note(
        self,
        note_id_or_path: str,
        overwrite: bool = False,
    ) -> NoteDocument:
        """Moves a note from inbox to notes directory with permanent validation."""
        doc = self.get_note(identifier=note_id_or_path)
        if doc is None:
            raise FileNotFoundError(f"Note '{note_id_or_path}' not found.")

        src_path = Path(doc.absolute_path)
        dest_dir = self._config.notes_path
        dest_dir.mkdir(parents=True, exist_ok=True)

        note_slug = doc.slug or generate_slug(text=doc.frontmatter.title)
        standardized_name = build_filename(
            timestamp_id=doc.frontmatter.id,
            slug=note_slug,
        )
        dest_path = dest_dir / standardized_name

        if dest_path.exists() and not overwrite and dest_path != src_path:
            raise FileExistsError(
                f"Destination '{dest_path.name}' already exists in notes/.",
            )

        content = src_path.read_text(encoding="utf-8")
        dest_path.write_text(content, encoding="utf-8")

        if src_path != dest_path and src_path.exists():
            src_path.unlink()

        self.sync_index()

        promoted_doc = self.get_note(identifier=str(dest_path.relative_to(self._config.root_path)))
        if promoted_doc is None:
            promoted_doc = parse_note_content(
                content=content,
                file_path=dest_path,
                folder=FOLDER_NOTES,
            )
        promoted_doc.validation_errors = validate_permanent_note_integrity(
            doc=promoted_doc,
        )

        return promoted_doc

    def create_canvas(self, payload: CreateCanvasInput) -> tuple[CanvasDocument, str]:
        """Creates a new Obsidian JSON Canvas 1.0 file in maps/."""
        maps_dir = self._config.maps_path
        maps_dir.mkdir(parents=True, exist_ok=True)

        canvas_id, _ = generate_timestamp_and_date()
        canvas_slug = generate_slug(text=payload.title)
        filename = f"{canvas_id}.{canvas_slug}.canvas"
        target_file = maps_dir / filename

        while target_file.exists():
            canvas_id, _ = generate_timestamp_and_date()
            filename = f"{canvas_id}.{canvas_slug}.canvas"
            target_file = maps_dir / filename

        nodes = [CanvasNode(**n) for n in payload.nodes]
        edges = [CanvasEdge(**e) for e in (payload.edges or [])]
        doc = CanvasDocument(nodes=nodes, edges=edges)

        canvas_dict = doc.model_dump(exclude_none=True)
        target_file.write_text(
            json.dumps(canvas_dict, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

        self.sync_index()
        rel_path = str(target_file.relative_to(self._config.root_path))
        return doc, rel_path

    def get_canvas_content(self, identifier: str) -> str | None:
        """Retrieves raw JSON content of a canvas file by ID or path."""
        self.sync_index()
        cleaned = identifier.strip()
        cleaned_no_ext = cleaned.removesuffix(".canvas")

        for p, info in self._canvas_cache.items():
            if (
                info["id"] == cleaned
                or info["id"] == cleaned_no_ext
                or info["relative_path"] == cleaned
                or Path(info["relative_path"]).name == cleaned
            ) and p.is_file():
                return p.read_text(encoding="utf-8")
        return None

    def generate_manifest(self) -> dict[str, Any]:
        """Generates a complete metadata-only manifest snapshot of the vault."""
        self.sync_index()
        all_notes = self.load_all_notes(folder=NoteFolder.ALL)
        notes_metadata = [
            {
                "id": note.id,
                "title": note.frontmatter.title,
                "folder": note.folder,
                "relative_path": note.relative_path,
                "language": note.frontmatter.language,
                "tags": note.frontmatter.tags,
                "alias": note.frontmatter.alias,
                "date": note.frontmatter.date,
                "wikilinks": note.wikilinks,
                "wikilinks_count": len(note.wikilinks),
                "char_count": note.char_count,
                "is_valid_zettelkasten": note.is_valid_zettelkasten,
            }
            for note in all_notes
        ]

        canvases_metadata = [
            {
                "id": c["id"],
                "title": c["title"],
                "relative_path": c["relative_path"],
            }
            for c in self._canvas_cache.values()
        ]

        return {
            "generated_at": datetime.now().astimezone().isoformat(),
            "vault_root": str(self._config.root_path.resolve()),
            "stats": self.get_vault_stats().model_dump(),
            "notes": notes_metadata,
            "canvases": canvases_metadata,
        }

    # [Public Statistics & Taxonomy Methods]

    def list_all_tags(self) -> list[TagCount]:
        """Collects all unique tags across the vault with occurrence counts in O(1)."""
        self.sync_index()
        return [
            TagCount(tag=tag, count=count)
            for tag, count in self._tag_counter.most_common()
        ]

    def get_vault_stats(self) -> VaultStats:
        """Calculates global metrics and connectivity statistics in O(N)."""
        self.sync_index()
        all_notes = [doc for _, doc in self._cache.values()]

        inbox_count = sum(1 for n in all_notes if n.folder == FOLDER_INBOX)
        notes_count = sum(1 for n in all_notes if n.folder == FOLDER_NOTES)
        maps_count = sum(1 for n in all_notes if n.folder == FOLDER_MAPS) + len(self._canvas_cache)

        total_chars = sum(note.char_count for note in all_notes)
        avg_chars = (total_chars / len(all_notes)) if all_notes else 0.0

        return VaultStats(
            total_notes=len(all_notes),
            inbox_count=inbox_count,
            notes_count=notes_count,
            maps_count=maps_count,
            tags_count=len(self._tag_counter),
            unique_tags=self.list_all_tags(),
            languages=dict(self._language_counter),
            orphan_count=len(self._orphan_ids),
            avg_char_count=round(avg_chars, 2),
        )

    def get_stats(self) -> VaultStats:
        """Alias for get_vault_stats."""
        return self.get_vault_stats()

    # [Private Helper Subroutines]

    def _resolve_target_directories(
        self,
        folder: NoteFolder | str,
    ) -> list[tuple[str, Path]]:
        folder_str = (
            folder.value if isinstance(folder, NoteFolder) else str(folder).lower()
        )

        if folder_str == NoteFolder.INBOX.value or folder_str == FOLDER_INBOX:
            return [(FOLDER_INBOX, self._config.inbox_path)]

        if folder_str == NoteFolder.NOTES.value or folder_str == FOLDER_NOTES:
            return [(FOLDER_NOTES, self._config.notes_path)]

        if folder_str == NoteFolder.MAPS.value or folder_str == FOLDER_MAPS:
            return [(FOLDER_MAPS, self._config.maps_path)]

        return [
            (FOLDER_INBOX, self._config.inbox_path),
            (FOLDER_NOTES, self._config.notes_path),
            (FOLDER_MAPS, self._config.maps_path),
        ]


__all__: Final[list[str]] = [
    "DEFAULT_LANGUAGE",
    "VALID_NOTE_EXTENSIONS",
    "SlipboxVault",
]
