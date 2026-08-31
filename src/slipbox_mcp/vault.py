"""
Vault management and file operations for Slipbox knowledge bases.
Coordinates loading, creation, modification, and promotion of notes across folders.
"""

import logging
from collections import Counter
from pathlib import Path
from typing import Final

from slipbox_mcp.config import (
    FOLDER_INBOX,
    FOLDER_MAPS,
    FOLDER_NOTES,
    SlipboxConfig,
)
from slipbox_mcp.models import (
    CreateNoteInput,
    NoteDocument,
    NoteFolder,
    NoteFrontmatter,
    TagCount,
    UpdateNoteInput,
    VaultStats,
)
from slipbox_mcp.parser import (
    parse_note_content,
    serialize_note,
)
from slipbox_mcp.validator import (
    build_filename,
    generate_formatted_date,
    generate_slug,
    generate_timestamp_id,
    is_valid_timestamp_id,
    validate_frontmatter,
    validate_permanent_note_integrity,
)

# [Constants & Invariants]

VALID_NOTE_EXTENSIONS: Final[tuple[str, ...]] = (".md", ".markdown")
DEFAULT_LANGUAGE: Final[str] = "pt"

logger = logging.getLogger("slipbox_mcp.vault")


# [Domain Class]


class SlipboxVault:
    """Provides high-level repository operations over the Slipbox filesystem."""

    def __init__(self, config: SlipboxConfig) -> None:
        self._config: SlipboxConfig = config
        self._config.ensure_directories_exist()
        
        # [In-Memory Cache & Indices]
        self._cache: dict[Path, tuple[int, NoteDocument]] = {}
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

            if note.frontmatter.lang:
                self._language_counter[note.frontmatter.lang] += 1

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
        """Creates a new note with integrity validation and standardized naming."""
        dest_folder = payload.folder.lower().strip()
        if dest_folder not in (FOLDER_INBOX, FOLDER_NOTES, FOLDER_MAPS):
            dest_folder = FOLDER_INBOX

        target_dir = self._config.root_path / dest_folder
        target_dir.mkdir(parents=True, exist_ok=True)

        note_id = payload.id or generate_timestamp_id()
        if not is_valid_timestamp_id(note_id):
            raise ValueError(f"Note ID '{note_id}' must be a 14-digit timestamp.")

        note_slug = payload.slug or generate_slug(text=payload.title)
        filename = build_filename(timestamp_id=note_id, slug=note_slug)
        target_file = target_dir / filename

        if target_file.exists() and not payload.overwrite:
            raise FileExistsError(
                f"File '{filename}' already exists in '{dest_folder}'. Use overwrite=True if intended.",
            )

        date_str = generate_formatted_date()
        frontmatter = NoteFrontmatter(
            id=note_id,
            title=payload.title.strip(),
            date=date_str,
            lang=payload.lang or DEFAULT_LANGUAGE,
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

    def update_note(self, payload: UpdateNoteInput) -> NoteDocument:
        """Updates an existing note while preserving frontmatter structure and blocks."""
        doc = self.get_note(identifier=payload.note_id_or_path)
        if doc is None:
            raise FileNotFoundError(f"Note '{payload.note_id_or_path}' not found.")

        target_file = Path(doc.absolute_path)

        updated_title = (
            payload.title.strip() if payload.title else doc.frontmatter.title
        )
        updated_subtitle = (
            payload.subtitle.strip()
            if payload.subtitle is not None
            else doc.h1_subtitle
        )
        updated_lang = payload.lang or doc.frontmatter.lang

        # Merge or replace tags
        updated_tags = list(doc.frontmatter.tags)
        if payload.tags is not None:
            updated_tags = list(payload.tags)
        if payload.append_tags:
            for tag in payload.append_tags:
                if tag not in updated_tags:
                    updated_tags.append(tag)

        # Merge or replace aliases
        updated_alias = list(doc.frontmatter.alias)
        if payload.alias is not None:
            updated_alias = list(payload.alias)

        # Update or append body
        updated_body = doc.body
        if payload.body is not None:
            updated_body = payload.body
        if payload.append_body:
            updated_body = f"{updated_body}\n\n{payload.append_body.strip()}".strip()

        # Update link-block
        updated_links = doc.link_block_raw
        if payload.link_block is not None:
            if isinstance(payload.link_block, list):
                updated_links = "\n".join(
                    f"- {item}" if not item.startswith("-") else item
                    for item in payload.link_block
                )
            else:
                updated_links = payload.link_block
        if payload.append_links:
            existing = [updated_links] if updated_links else []
            for link in payload.append_links:
                formatted = f"- {link}" if not link.startswith("-") else link
                existing.append(formatted)
            updated_links = "\n".join(existing)

        # Update glossary-block
        updated_glossary = doc.glossary_block_raw
        if payload.glossary_block is not None:
            if isinstance(payload.glossary_block, list):
                updated_glossary = "\n".join(
                    f"- {item}" if not item.startswith("-") else item
                    for item in payload.glossary_block
                )
            else:
                updated_glossary = payload.glossary_block
        if payload.append_glossary:
            existing = [updated_glossary] if updated_glossary else []
            for item in payload.append_glossary:
                formatted = f"- {item}" if not item.startswith("-") else item
                existing.append(formatted)
            updated_glossary = "\n".join(existing)

        updated_fm = NoteFrontmatter(
            id=doc.frontmatter.id,
            title=updated_title,
            date=doc.frontmatter.date,
            lang=updated_lang,
            tags=updated_tags,
            alias=updated_alias,
        )

        serialized = serialize_note(
            frontmatter=updated_fm,
            title=updated_title,
            subtitle=updated_subtitle,
            body=updated_body,
            link_block=updated_links,
            glossary_block=updated_glossary,
        )

        target_file.write_text(serialized, encoding="utf-8")

        # Sync cache to update indices immediately
        self.sync_index()

        updated_doc = self.get_note(identifier=str(target_file.relative_to(self._config.root_path)))
        if updated_doc is None:
            updated_doc = parse_note_content(
                content=serialized,
                file_path=target_file,
                folder=doc.folder,
            )

        return updated_doc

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
        maps_count = sum(1 for n in all_notes if n.folder == FOLDER_MAPS)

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
