"""
Vault management and file operations for Slipbox knowledge bases.

Coordinates loading, creation, modification, and promotion of notes across folders
using atomic writes, rollback handlers, and blast-radius path containment.
"""

import json
import logging
import re
from collections import Counter
from pathlib import Path
from typing import Any, Final

from slipbox_mcp.blocks import (
    SUPPORTED_BLOCKS,
    format_link_bullet,
    insert_link_into_content,
    remove_link_from_content,
)
from slipbox_mcp.config import (
    FOLDER_ARCHIVE,
    FOLDER_INBOX,
    FOLDER_MAPS,
    FOLDER_NOTES,
    SlipboxConfig,
)
from slipbox_mcp.database import VaultDatabase
from slipbox_mcp.exceptions import (
    DuplicateNoteError,
    InvalidBlockTypeError,
    NoteNotFoundError,
    PathTraversalError,
    VaultValidationError,
)
from slipbox_mcp.fs import (
    atomic_write_text,
    safe_resolve_child,
)
from slipbox_mcp.models import (
    BacklinkItem,
    CanvasDocument,
    CanvasEdge,
    CanvasNode,
    CreateCanvasInput,
    CreateNoteInput,
    LinkNotesInput,
    NoteDocument,
    NoteFolder,
    NoteFrontmatter,
    OutgoingLinkItem,
    RenameNoteInput,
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
    lint_note_document,
    validate_frontmatter,
    validate_permanent_note_integrity,
)

# [Constants & Invariants]

VALID_NOTE_EXTENSIONS: Final[tuple[str, ...]] = (".md", ".markdown")
DEFAULT_LANGUAGE: Final[str] = "pt"

logger: logging.Logger = logging.getLogger("slipbox_mcp.vault")


# [Domain Repository Class]


class SlipboxVault:
    """High-level repository operations over the Slipbox filesystem."""

    def __init__(self, config: SlipboxConfig) -> None:
        if config is None:
            raise TypeError("SlipboxVault: 'config' dependency cannot be None.")

        self._config: SlipboxConfig = config
        self._config.ensure_directories_exist()

        self._database = VaultDatabase(
            db_path=self._config.database_path,
            vault_root=self._config.root_path,
        )

        # In-Memory Cache & Indices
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
    def database(self) -> VaultDatabase:
        """The SQLite database index for this vault."""
        return self._database

    @property
    def incoming_links(self) -> dict[str, set[str]]:
        """Index of incoming backlinks mapped to source note IDs."""
        self.sync_index()
        return self._incoming_links

    @property
    def orphan_ids(self) -> set[str]:
        """Set of note IDs identified as orphans (zero in/out connections)."""
        self.sync_index()
        return self._orphan_ids

    # [Public Synchronization & Query Methods]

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
                    self._database.upsert_note(doc=doc, mtime_ns=mtime_ns)
                    modified = True
                except (OSError, ValueError, UnicodeDecodeError) as exc:
                    logger.debug(
                        "Skipping unreadable or malformed note '%s': %s",
                        file_path,
                        exc,
                    )

        # Evict deleted files from cache and database
        removed_paths = set(self._cache.keys()) - existing_paths
        if removed_paths:
            for p in removed_paths:
                self._cache.pop(p, None)
            valid_note_ids = {doc.id for _, doc in self._cache.values()}
            self._database.delete_notes_not_in(valid_ids=valid_note_ids)
            modified = True

        # Scan maps for .canvas files
        if self._config.maps_path.exists():
            existing_canvas: set[Path] = set()
            for canvas_file in self._config.maps_path.glob("*.canvas"):
                if canvas_file.name.startswith("."):
                    continue

                res_cp = canvas_file.resolve()
                existing_canvas.add(res_cp)
                try:
                    stat_res = canvas_file.stat()
                    canvas_mtime_ns = stat_res.st_mtime_ns
                except OSError:
                    continue

                match = re.match(r"^(\d{14})\.(.+)\.canvas$", canvas_file.name)
                c_id = match.group(1) if match else canvas_file.stem
                c_slug = match.group(2) if match else canvas_file.stem
                c_title = c_slug.replace("-", " ")
                rel_p = str(canvas_file.relative_to(self._config.root_path))

                self._canvas_cache[res_cp] = {
                    "id": c_id,
                    "title": c_title,
                    "relative_path": rel_p,
                    "file_path": str(res_cp),
                }

                try:
                    raw_canvas_text = canvas_file.read_text(encoding="utf-8")
                    canvas_data = json.loads(raw_canvas_text)
                    self._database.upsert_canvas(
                        canvas_id=c_id,
                        slug=c_slug,
                        title=c_title,
                        relative_path=rel_p,
                        mtime_ns=canvas_mtime_ns,
                        nodes=canvas_data.get("nodes", []),
                        edges=canvas_data.get("edges", []),
                    )
                except (OSError, ValueError, json.JSONDecodeError) as exc:
                    logger.debug("Skipping unreadable canvas '%s': %s", canvas_file, exc)

            removed_canvas = set(self._canvas_cache.keys()) - existing_canvas
            if removed_canvas:
                for cp in removed_canvas:
                    self._canvas_cache.pop(cp, None)
                valid_canvas_ids = {c["id"] for c in self._canvas_cache.values()}
                self._database.delete_canvases_not_in(valid_ids=valid_canvas_ids)

        if modified or not self._indices_built:
            self._rebuild_indices()

    def load_all_notes(
        self,
        folder: NoteFolder | str = NoteFolder.ALL,
    ) -> list[NoteDocument]:
        """Returns all cached notes matching the folder filter, syncing if needed."""
        self.sync_index()
        folder_str = folder.value if isinstance(folder, NoteFolder) else str(folder).lower()

        if folder_str == NoteFolder.ALL.value or folder_str == "all":
            return [doc for _, doc in self._cache.values()]

        return [doc for _, doc in self._cache.values() if doc.folder == folder_str]

    def get_note(self, identifier: str) -> NoteDocument | None:
        """Finds a note by timestamp ID, relative path, filename, title, or alias in O(1)."""
        cleaned = identifier.strip()
        cleaned_no_ext = cleaned.removesuffix(".md")

        # 1. Fast indexed cache lookup
        cached = (
            self._path_map.get(cleaned) or self._id_map.get(cleaned_no_ext) or self._path_map.get(cleaned_no_ext) or self._path_map.get(cleaned.lower()) or self._path_map.get(cleaned_no_ext.lower())
        )
        if cached is not None:
            return cached

        # 2. Direct path check with blast-radius containment check
        try:
            direct_path = safe_resolve_child(
                root_path=self._config.root_path,
                candidate=cleaned,
            )
            if direct_path.is_file():
                self.sync_index()
                rel_str = str(direct_path.relative_to(self._config.root_path))
                if rel_str in self._path_map:
                    return self._path_map[rel_str]
        except (PathTraversalError, ValueError):
            return None

        # 3. Targeted search for */<id>.*.md without scanning full vault
        if is_valid_timestamp_id(id_str=cleaned_no_ext):
            for target_dir in (
                self._config.notes_path,
                self._config.inbox_path,
                self._config.archive_path,
                self._config.maps_path,
            ):
                if target_dir.exists():
                    matches = list(target_dir.glob(f"{cleaned_no_ext}*.md"))
                    if matches:
                        self.sync_index()
                        return self._id_map.get(cleaned_no_ext)

        # 4. Full sync fallback
        self.sync_index()
        return (
            self._path_map.get(cleaned) or self._id_map.get(cleaned_no_ext) or self._path_map.get(cleaned_no_ext) or self._path_map.get(cleaned.lower()) or self._path_map.get(cleaned_no_ext.lower())
        )

    # [Public Mutation Methods with Rollback Handlers]

    def create_note(self, payload: CreateNoteInput) -> tuple[NoteDocument, str]:
        """Creates a new note strictly targeting inbox/ with auto-generated ID and slug."""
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
            body=payload.body.strip(),
            link_block=payload.link_block,
            glossary_block=payload.glossary_block,
        )

        atomic_write_text(target_path=target_file, content=serialized_content)

        self.sync_index()

        rel_path = str(target_file.relative_to(self._config.root_path))
        doc = self.get_note(identifier=note_id)
        if doc is None:
            doc = parse_note_content(
                content=serialized_content,
                file_path=target_file,
                folder=FOLDER_INBOX,
            )

        return doc, rel_path

    def link_notes(self, payload: LinkNotesInput) -> NoteDocument:
        """Adds a link to a target note or concept with compensating rollback."""
        if payload.block_type not in SUPPORTED_BLOCKS:
            raise InvalidBlockTypeError(
                block_type=payload.block_type,
                allowed_blocks=SUPPORTED_BLOCKS,
            )

        source_doc = self.get_note(identifier=payload.source_id_or_path)
        if source_doc is None:
            raise NoteNotFoundError(identifier=payload.source_id_or_path)

        target_doc = self.get_note(identifier=payload.target_slug_or_id)
        desc = payload.description.strip() if payload.description else ""

        if target_doc is not None:
            target_ref = f"{target_doc.id}.{target_doc.slug}"
        else:
            clean_input = payload.target_slug_or_id.strip()
            if clean_input.startswith("[[") and clean_input.endswith("]]"):
                clean_input = clean_input[2:-2].strip()
            target_ref = clean_input

        link_line = format_link_bullet(target=target_ref, description=desc)

        source_path = Path(source_doc.absolute_path)
        original_source_content = source_path.read_text(encoding="utf-8")
        updated_source_content = insert_link_into_content(
            content=original_source_content,
            block_type=payload.block_type,
            new_line=link_line,
        )

        # Step 1: Write updated source note
        atomic_write_text(target_path=source_path, content=updated_source_content)

        # Step 2: If bidirectional, update target note with compensating rollback handler
        if payload.bidirectional and target_doc is not None:
            target_path = Path(target_doc.absolute_path)
            original_target_content = target_path.read_text(encoding="utf-8")
            source_ref = f"{source_doc.id}.{source_doc.slug}"
            rev_line = format_link_bullet(target=source_ref, description=desc)

            updated_target = insert_link_into_content(
                content=original_target_content,
                block_type=payload.block_type,
                new_line=rev_line,
            )

            try:
                atomic_write_text(target_path=target_path, content=updated_target)
            except Exception:
                # Compensating rollback: restore source note to its original state
                atomic_write_text(target_path=source_path, content=original_source_content)
                self.sync_index()
                raise

        self.sync_index()
        updated_source = self.get_note(identifier=source_doc.id)

        return updated_source or source_doc

    def unlink_notes(self, payload: UnlinkNotesInput) -> NoteDocument:
        """Removes a link to a target note or concept with compensating rollback."""
        if payload.block_type not in SUPPORTED_BLOCKS:
            raise InvalidBlockTypeError(
                block_type=payload.block_type,
                allowed_blocks=SUPPORTED_BLOCKS,
            )

        source_doc = self.get_note(identifier=payload.source_id_or_path)
        if source_doc is None:
            raise NoteNotFoundError(identifier=payload.source_id_or_path)

        target_doc = self.get_note(identifier=payload.target_slug_or_id)
        clean_target = payload.target_slug_or_id.strip()
        if clean_target.startswith("[[") and clean_target.endswith("]]"):
            clean_target = clean_target[2:-2].strip()

        target_patterns = [clean_target]
        if target_doc is not None:
            target_patterns.extend(
                [
                    target_doc.id,
                    target_doc.slug,
                    f"{target_doc.id}.{target_doc.slug}",
                    target_doc.frontmatter.title,
                ]
            )

        source_path = Path(source_doc.absolute_path)
        original_source_content = source_path.read_text(encoding="utf-8")
        updated_source_content = remove_link_from_content(
            content=original_source_content,
            block_type=payload.block_type,
            target_patterns=target_patterns,
        )

        # Step 1: Write updated source note
        atomic_write_text(target_path=source_path, content=updated_source_content)

        # Step 2: If bidirectional, remove reverse link with compensating rollback handler
        if payload.bidirectional and target_doc is not None:
            source_patterns = [
                source_doc.id,
                source_doc.slug,
                f"{source_doc.id}.{source_doc.slug}",
                source_doc.frontmatter.title,
            ]
            target_path = Path(target_doc.absolute_path)
            original_target_content = target_path.read_text(encoding="utf-8")
            updated_target = remove_link_from_content(
                content=original_target_content,
                block_type=payload.block_type,
                target_patterns=source_patterns,
            )

            try:
                atomic_write_text(target_path=target_path, content=updated_target)
            except Exception:
                # Compensating rollback: restore source note to its original state
                atomic_write_text(target_path=source_path, content=original_source_content)
                self.sync_index()
                raise

        self.sync_index()
        updated_source = self.get_note(identifier=source_doc.id)

        return updated_source or source_doc

    def promote_note(self, note_id_or_path: str) -> NoteDocument:
        """Moves a fleeting note from inbox to notes directory with permanent validation and rollback."""
        doc = self.get_note(identifier=f"inbox/{note_id_or_path}")
        if doc is None:
            for cached_doc in self.load_all_notes(folder=FOLDER_INBOX):
                if cached_doc.id == note_id_or_path or cached_doc.slug == note_id_or_path or Path(cached_doc.relative_path).name == note_id_or_path:
                    doc = cached_doc
                    break
        if doc is None:
            doc = self.get_note(identifier=note_id_or_path)

        if doc is None:
            raise NoteNotFoundError(identifier=note_id_or_path)

        src_path = Path(doc.absolute_path)
        dest_dir = self._config.notes_path
        dest_dir.mkdir(parents=True, exist_ok=True)

        # Enforce permanent Zettelkasten integrity rules before moving
        validation_errors = validate_permanent_note_integrity(doc=doc)
        if validation_errors:
            raise VaultValidationError(errors=validation_errors)

        note_slug = doc.slug or generate_slug(text=doc.frontmatter.title)
        standardized_name = build_filename(
            timestamp_id=doc.frontmatter.id,
            slug=note_slug,
        )
        dest_path = dest_dir / standardized_name

        if dest_path.exists() and dest_path != src_path:
            raise DuplicateNoteError(target_path=str(dest_path.name))

        content = src_path.read_text(encoding="utf-8")

        # Step 1: Atomically write to destination
        atomic_write_text(target_path=dest_path, content=content)

        # Step 2: Remove source if distinct, with rollback of destination on error
        if src_path != dest_path and src_path.exists():
            try:
                src_path.unlink()
            except Exception:
                if dest_path.exists():
                    dest_path.unlink(missing_ok=True)
                raise

        self.sync_index()

        promoted_doc = self.get_note(identifier=str(dest_path.relative_to(self._config.root_path)))
        if promoted_doc is None:
            promoted_doc = parse_note_content(
                content=content,
                file_path=dest_path,
                folder=FOLDER_NOTES,
            )

        promoted_doc.validation_errors = []
        return promoted_doc

    def demote_note(self, note_id_or_path: str) -> NoteDocument:
        """Moves a permanent note from notes back to inbox directory with rollback handler."""
        doc = self.get_note(identifier=f"notes/{note_id_or_path}")
        if doc is None:
            for cached_doc in self.load_all_notes(folder=FOLDER_NOTES):
                if cached_doc.id == note_id_or_path or cached_doc.slug == note_id_or_path or Path(cached_doc.relative_path).name == note_id_or_path:
                    doc = cached_doc
                    break
        if doc is None:
            doc = self.get_note(identifier=note_id_or_path)

        if doc is None:
            raise NoteNotFoundError(identifier=note_id_or_path)

        src_path = Path(doc.absolute_path)
        dest_dir = self._config.inbox_path
        dest_dir.mkdir(parents=True, exist_ok=True)

        note_slug = doc.slug or generate_slug(text=doc.frontmatter.title)
        standardized_name = build_filename(
            timestamp_id=doc.frontmatter.id,
            slug=note_slug,
        )
        dest_path = dest_dir / standardized_name

        if dest_path.exists() and dest_path != src_path:
            raise DuplicateNoteError(target_path=str(dest_path.name))

        content = src_path.read_text(encoding="utf-8")

        # Step 1: Atomically write to destination
        atomic_write_text(target_path=dest_path, content=content)

        # Step 2: Remove source if distinct, with rollback of destination on error
        if src_path != dest_path and src_path.exists():
            try:
                src_path.unlink()
            except Exception:
                if dest_path.exists():
                    dest_path.unlink(missing_ok=True)
                raise

        self.sync_index()

        demoted_doc = self.get_note(identifier=str(dest_path.relative_to(self._config.root_path)))
        if demoted_doc is None:
            demoted_doc = parse_note_content(
                content=content,
                file_path=dest_path,
                folder=FOLDER_INBOX,
            )

        return demoted_doc

    def archive_note(self, note_id_or_path: str) -> NoteDocument:
        """Moves a note from inbox or notes to archive directory with rollback handler."""
        # Find note in inbox or notes first
        doc = self.get_note(identifier=f"notes/{note_id_or_path}") or self.get_note(identifier=f"inbox/{note_id_or_path}")
        if doc is None:
            doc = self.get_note(identifier=note_id_or_path)

        if doc is None:
            raise NoteNotFoundError(identifier=note_id_or_path)

        if doc.folder == FOLDER_ARCHIVE:
            raise DuplicateNoteError(target_path=f"archive/{doc.id}")

        src_path = Path(doc.absolute_path)
        dest_dir = self._config.archive_path
        dest_dir.mkdir(parents=True, exist_ok=True)

        note_slug = doc.slug or generate_slug(text=doc.frontmatter.title)
        standardized_name = build_filename(
            timestamp_id=doc.frontmatter.id,
            slug=note_slug,
        )
        dest_path = dest_dir / standardized_name

        if dest_path.exists():
            raise DuplicateNoteError(target_path=str(dest_path.name))

        content = src_path.read_text(encoding="utf-8")

        # Step 1: Atomically write to destination
        atomic_write_text(target_path=dest_path, content=content)

        # Step 2: Remove source if distinct, with rollback of destination on error
        if src_path != dest_path and src_path.exists():
            try:
                src_path.unlink()
            except Exception:
                if dest_path.exists():
                    dest_path.unlink(missing_ok=True)
                raise

        self.sync_index()

        archived_doc = self.get_note(identifier=str(dest_path.relative_to(self._config.root_path)))
        if archived_doc is None:
            archived_doc = parse_note_content(
                content=content,
                file_path=dest_path,
                folder=FOLDER_ARCHIVE,
            )

        return archived_doc

    def unarchive_note(
        self,
        note_id_or_path: str,
        destination_folder: str | None = None,
        destination: str | None = None,
    ) -> NoteDocument:
        """Moves an archived note back to inbox or notes directory with rollback handler."""
        doc = self.get_note(identifier=f"archive/{note_id_or_path}")
        if doc is None:
            for cached_doc in self.load_all_notes(folder=FOLDER_ARCHIVE):
                if cached_doc.id == note_id_or_path or cached_doc.slug == note_id_or_path or Path(cached_doc.relative_path).name == note_id_or_path:
                    doc = cached_doc
                    break
        if doc is None:
            doc = self.get_note(identifier=note_id_or_path)

        if doc is None:
            raise NoteNotFoundError(identifier=note_id_or_path)

        target_folder = destination or destination_folder or "inbox"
        clean_folder = target_folder.strip().lower()
        if clean_folder not in (FOLDER_INBOX, FOLDER_NOTES):
            raise ValueError(
                f"Invalid destination folder '{target_folder}'. Must be 'inbox' or 'notes'.",
            )

        if clean_folder == FOLDER_NOTES:
            validation_errors = validate_permanent_note_integrity(doc=doc)
            if validation_errors:
                raise VaultValidationError(errors=validation_errors)

        dest_dir = self._config.inbox_path if clean_folder == FOLDER_INBOX else self._config.notes_path
        dest_dir.mkdir(parents=True, exist_ok=True)

        src_path = Path(doc.absolute_path)
        note_slug = doc.slug or generate_slug(text=doc.frontmatter.title)
        standardized_name = build_filename(
            timestamp_id=doc.frontmatter.id,
            slug=note_slug,
        )
        dest_path = dest_dir / standardized_name

        if dest_path.exists() and dest_path != src_path:
            raise DuplicateNoteError(target_path=str(dest_path.name))

        content = src_path.read_text(encoding="utf-8")

        # Step 1: Atomically write to destination
        atomic_write_text(target_path=dest_path, content=content)

        # Step 2: Remove source if distinct, with rollback on error
        if src_path != dest_path and src_path.exists():
            try:
                src_path.unlink()
            except Exception:
                if dest_path.exists():
                    dest_path.unlink(missing_ok=True)
                raise

        self.sync_index()

        restored_doc = self.get_note(identifier=str(dest_path.relative_to(self._config.root_path)))
        if restored_doc is None:
            restored_doc = parse_note_content(
                content=content,
                file_path=dest_path,
                folder=clean_folder,
            )

        return restored_doc

    def get_backlinks(self, note_id_or_path: str) -> list[BacklinkItem]:
        """Retrieves all incoming links referencing this note."""
        doc = self.get_note(identifier=note_id_or_path)
        if doc is None:
            raise NoteNotFoundError(identifier=note_id_or_path)

        raw_links = self._database.get_backlinks_for_note(
            note_id=doc.id,
            note_slug=doc.slug,
            title=doc.frontmatter.title,
            aliases=doc.frontmatter.alias,
        )

        return [
            BacklinkItem(
                source_id=item["source_id"],
                source_title=item["source_title"],
                source_relative_path=item["source_relative_path"],
                source_folder=item["source_folder"],
                target_ref=item["target_ref"],
                description=item.get("description"),
                block_type=item["block_type"],
            )
            for item in raw_links
        ]

    def get_outgoing_links(self, note_id_or_path: str) -> list[OutgoingLinkItem]:
        """Retrieves all outgoing references and concepts linked from this note."""
        doc = self.get_note(identifier=note_id_or_path)
        if doc is None:
            raise NoteNotFoundError(identifier=note_id_or_path)

        raw_links = self._database.get_outgoing_links_for_note(source_id=doc.id)

        return [
            OutgoingLinkItem(
                target_ref=item["target_ref"],
                target_id=item.get("target_id"),
                target_title=item.get("target_title"),
                target_relative_path=item.get("target_relative_path"),
                target_folder=item.get("target_folder"),
                description=item.get("description"),
                block_type=item["block_type"],
                is_resolved=item.get("is_resolved", False),
            )
            for item in raw_links
        ]

    def lint_note(
        self,
        note_id_or_path: str = "",
        all_notes: bool = False,
        folder: NoteFolder | str = NoteFolder.ALL,
    ) -> dict[str, Any]:
        """Runs linting and structural analysis on a single note or across the vault."""
        clean_id = note_id_or_path.strip()

        if all_notes or clean_id == "all" or (not clean_id and not note_id_or_path):
            notes = self.load_all_notes(folder=folder)
            reports = [lint_note_document(doc=n) for n in notes]
            valid_count = sum(1 for r in reports if r.is_valid_for_promotion)
            invalid_count = len(reports) - valid_count

            return {
                "total_checked": len(reports),
                "valid_for_promotion_count": valid_count,
                "needs_attention_count": invalid_count,
                "reports": [r.model_dump() for r in reports],
            }

        doc = self.get_note(identifier=clean_id)
        if doc is None:
            raise NoteNotFoundError(identifier=clean_id)

        report = lint_note_document(doc=doc)
        return report.model_dump()

    def rename_note(
        self,
        payload: RenameNoteInput | None = None,
        note_id_or_path: str | None = None,
        new_title: str | None = None,
        new_slug: str | None = None,
        update_references: bool = True,
    ) -> NoteDocument:
        """Renames a note's title and slug while preserving its immutable timestamp ID."""
        if payload is not None:
            target_id_or_path = payload.note_id_or_path
            target_title = payload.new_title
            target_slug = payload.new_slug
            target_update_refs = payload.update_references
        else:
            if note_id_or_path is None or new_title is None:
                raise ValueError("rename_note requires either payload or note_id_or_path and new_title.")
            target_id_or_path = note_id_or_path
            target_title = new_title
            target_slug = new_slug
            target_update_refs = update_references

        clean_title = target_title.strip()
        if not clean_title:
            raise ValueError("rename_note: 'new_title' must not be empty.")

        doc = self.get_note(identifier=target_id_or_path)
        if doc is None:
            raise NoteNotFoundError(identifier=target_id_or_path)

        old_slug = doc.slug
        old_id = doc.id
        old_path = Path(doc.absolute_path)
        target_dir = old_path.parent

        slug = target_slug.strip() if target_slug and target_slug.strip() else generate_slug(text=clean_title)
        new_filename = build_filename(timestamp_id=old_id, slug=slug)
        new_path = target_dir / new_filename

        if new_path.exists() and new_path != old_path:
            raise DuplicateNoteError(target_path=str(new_path.name))

        old_content = old_path.read_text(encoding="utf-8")
        updated_content = _update_note_title_and_heading(
            content=old_content,
            new_title=clean_title,
        )

        touched_files: dict[Path, str] = {}
        if target_update_refs:
            old_targets = [
                f"[[{old_id}.{old_slug}]]",
                f"[[{old_slug}]]",
            ]
            new_target_ref = f"[[{old_id}.{slug}]]"

            all_notes = self.load_all_notes(folder=NoteFolder.ALL)
            for other_note in all_notes:
                if other_note.id == old_id:
                    continue

                other_file = Path(other_note.absolute_path)
                other_text = other_note.raw_content
                modified_text = other_text

                for old_ref in old_targets:
                    if old_ref in modified_text:
                        modified_text = modified_text.replace(old_ref, new_target_ref)

                if modified_text != other_text:
                    touched_files[other_file] = other_text

            old_rel_path = str(old_path.relative_to(self._config.root_path))
            new_rel_path = str(new_path.relative_to(self._config.root_path))
            if self._config.maps_path.exists():
                for canvas_file in self._config.maps_path.glob("*.canvas"):
                    canvas_text = canvas_file.read_text(encoding="utf-8")
                    if old_rel_path in canvas_text:
                        touched_files[canvas_file] = canvas_text

        modified_written: list[Path] = []
        try:
            if update_references:
                for file_path, original_text in touched_files.items():
                    if file_path.suffix == ".canvas":
                        new_canvas_text = original_text.replace(old_rel_path, new_rel_path)
                        atomic_write_text(target_path=file_path, content=new_canvas_text)
                    else:
                        new_note_text = original_text
                        for old_ref in (f"[[{old_id}.{old_slug}]]", f"[[{old_slug}]]"):
                            new_note_text = new_note_text.replace(old_ref, f"[[{old_id}.{slug}]]")
                        atomic_write_text(target_path=file_path, content=new_note_text)
                    modified_written.append(file_path)

            atomic_write_text(target_path=new_path, content=updated_content)

            if new_path != old_path and old_path.exists():
                old_path.unlink()

        except Exception:
            for file_path in modified_written:
                orig = touched_files.get(file_path)
                if orig is not None:
                    atomic_write_text(target_path=file_path, content=orig)

            if new_path.exists() and new_path != old_path:
                new_path.unlink(missing_ok=True)
            if not old_path.exists():
                atomic_write_text(target_path=old_path, content=old_content)

            self.sync_index()
            raise

        self.sync_index()

        renamed_doc = self.get_note(identifier=old_id)
        if renamed_doc is None:
            renamed_doc = parse_note_content(
                content=updated_content,
                file_path=new_path,
                folder=doc.folder,
            )

        return renamed_doc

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
        serialized_json = json.dumps(canvas_dict, indent=2, ensure_ascii=False) + "\n"

        atomic_write_text(target_path=target_file, content=serialized_json)

        self.sync_index()
        rel_path = str(target_file.relative_to(self._config.root_path))

        return doc, rel_path

    def get_canvas_content(self, identifier: str) -> str | None:
        """Retrieves raw JSON content of a canvas file by ID or path."""
        self.sync_index()
        cleaned = identifier.strip()
        cleaned_no_ext = cleaned.removesuffix(".canvas")

        for p, info in self._canvas_cache.items():
            if (info["id"] == cleaned or info["id"] == cleaned_no_ext or info["relative_path"] == cleaned or Path(info["relative_path"]).name == cleaned) and p.is_file():
                return p.read_text(encoding="utf-8")

        return None

    def list_all_tags(self) -> list[TagCount]:
        """Collects all unique tags across the vault with occurrence counts in O(1)."""
        self.sync_index()
        return [TagCount(tag=tag, count=count) for tag, count in self._tag_counter.most_common()]

    def get_vault_stats(self) -> VaultStats:
        """Calculates global metrics and connectivity statistics in O(N)."""
        self.sync_index()
        all_notes = [doc for _, doc in self._cache.values()]

        inbox_count = sum(1 for n in all_notes if n.folder == FOLDER_INBOX)
        notes_count = sum(1 for n in all_notes if n.folder == FOLDER_NOTES)
        archive_count = sum(1 for n in all_notes if n.folder == FOLDER_ARCHIVE)
        maps_count = sum(1 for n in all_notes if n.folder == FOLDER_MAPS) + len(self._canvas_cache)

        total_chars = sum(note.char_count for note in all_notes)
        avg_chars = (total_chars / len(all_notes)) if all_notes else 0.0

        return VaultStats(
            total_notes=len(all_notes),
            inbox_count=inbox_count,
            notes_count=notes_count,
            archive_count=archive_count,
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

    # [Private Indexing & Resolution Subroutines]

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
                self._incoming_links.setdefault(link, set()).add(note.id)
                self._incoming_links.setdefault(cleaned_link, set()).add(note.id)
                self._incoming_links.setdefault(cleaned_link.lower(), set()).add(note.id)

                target_id = self._target_to_note_id.get(link) or self._target_to_note_id.get(cleaned_link) or self._target_to_note_id.get(cleaned_link.lower())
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

    def _resolve_target_directories(
        self,
        folder: NoteFolder | str,
    ) -> list[tuple[str, Path]]:
        folder_str = folder.value if isinstance(folder, NoteFolder) else str(folder).lower()

        if folder_str == NoteFolder.INBOX.value or folder_str == FOLDER_INBOX:
            return [(FOLDER_INBOX, self._config.inbox_path)]

        if folder_str == NoteFolder.NOTES.value or folder_str == FOLDER_NOTES:
            return [(FOLDER_NOTES, self._config.notes_path)]

        if folder_str == NoteFolder.MAPS.value or folder_str == FOLDER_MAPS:
            return [(FOLDER_MAPS, self._config.maps_path)]

        if folder_str == NoteFolder.ARCHIVE.value or folder_str == FOLDER_ARCHIVE:
            return [(FOLDER_ARCHIVE, self._config.archive_path)]

        targets = [
            (FOLDER_INBOX, self._config.inbox_path),
            (FOLDER_NOTES, self._config.notes_path),
            (FOLDER_MAPS, self._config.maps_path),
        ]
        if self._config.archive_path.exists():
            targets.append((FOLDER_ARCHIVE, self._config.archive_path))

        return targets


def _update_note_title_and_heading(content: str, new_title: str) -> str:
    """Helper to update frontmatter title and H1 heading preserving subtitles."""
    # 1. Update frontmatter title
    content = re.sub(
        r"^title:\s*.*$",
        f"title: {new_title}",
        content,
        count=1,
        flags=re.MULTILINE,
    )

    # 2. Update H1 heading
    def _replace_h1(match: re.Match[str]) -> str:
        current_h1 = match.group(1).strip()
        if ":" in current_h1:
            _, subtitle = current_h1.split(":", 1)
            return f"# {new_title}: {subtitle.strip()}"
        return f"# {new_title}"

    content = re.sub(
        r"^#\s+(.+)$",
        _replace_h1,
        content,
        count=1,
        flags=re.MULTILINE,
    )

    return content


__all__: Final[list[str]] = [
    "DEFAULT_LANGUAGE",
    "VALID_NOTE_EXTENSIONS",
    "SlipboxVault",
]
