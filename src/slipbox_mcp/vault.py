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

    @property
    def config(self) -> SlipboxConfig:
        """The configuration settings for this vault."""
        return self._config

    # [Public Query Methods]

    def load_all_notes(
        self,
        folder: NoteFolder | str = NoteFolder.ALL,
    ) -> list[NoteDocument]:
        """Scans the vault and parses all matching notes."""
        target_dirs = self._resolve_target_directories(folder=folder)
        notes: list[NoteDocument] = []

        for folder_name, dir_path in target_dirs:
            if not dir_path.exists():
                continue

            for file_path in dir_path.glob("*.md"):
                if file_path.name.startswith("."):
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
                    notes.append(doc)
                except (OSError, ValueError, UnicodeDecodeError) as exc:
                    logger.debug(
                        "Skipping unreadable or malformed note '%s': %s",
                        file_path,
                        exc,
                    )

        return notes

    def get_note(self, identifier: str) -> NoteDocument | None:
        """Finds a note by timestamp ID, relative path, or filename."""
        cleaned_id = identifier.strip().removesuffix(".md")

        # Direct path check
        direct_path = self._config.root_path / identifier
        if direct_path.is_file():
            folder = direct_path.parent.name
            return parse_note_content(
                content=direct_path.read_text(encoding="utf-8"),
                file_path=direct_path,
                folder=folder,
            )

        all_notes = self.load_all_notes(folder=NoteFolder.ALL)

        for note in all_notes:
            if note.id == cleaned_id:
                return note
            if note.relative_path == identifier:
                return note
            if Path(note.relative_path).name == identifier:
                return note
            if Path(note.relative_path).stem == cleaned_id:
                return note

        return None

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

        doc = parse_note_content(
            content=serialized_content,
            file_path=target_file,
            folder=dest_folder,
        )

        return doc, str(target_file.relative_to(self._config.root_path))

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

        return parse_note_content(
            content=serialized,
            file_path=target_file,
            folder=doc.folder,
        )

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
        """Collects all unique tags across the vault with occurrence counts."""
        notes = self.load_all_notes(folder=NoteFolder.ALL)
        counter: Counter[str] = Counter()

        for note in notes:
            for tag in note.frontmatter.tags:
                if tag:
                    counter[tag] += 1

        sorted_tags = [
            TagCount(tag=tag, count=count) for tag, count in counter.most_common()
        ]

        return sorted_tags

    def get_vault_stats(self) -> VaultStats:
        """Calculates global metrics and connectivity statistics."""
        all_notes = self.load_all_notes(folder=NoteFolder.ALL)

        inbox_count = sum(1 for n in all_notes if n.folder == FOLDER_INBOX)
        notes_count = sum(1 for n in all_notes if n.folder == FOLDER_NOTES)
        maps_count = sum(1 for n in all_notes if n.folder == FOLDER_MAPS)

        tag_counter: Counter[str] = Counter()
        lang_counter: Counter[str] = Counter()
        total_chars = 0

        # Build graph for orphan detection
        incoming_links: dict[str, int] = {n.id: 0 for n in all_notes}

        for note in all_notes:
            total_chars += note.char_count
            lang_counter[note.frontmatter.lang] += 1
            for tag in note.frontmatter.tags:
                if tag:
                    tag_counter[tag] += 1

            for link in note.wikilinks:
                for target_note in all_notes:
                    if (
                        link == target_note.id
                        or link == target_note.frontmatter.title
                        or link in target_note.frontmatter.alias
                        or link == Path(target_note.relative_path).name
                        or link == Path(target_note.relative_path).stem
                    ):
                        incoming_links[target_note.id] += 1

        orphan_count = sum(
            1
            for note in all_notes
            if len(note.wikilinks) == 0 and incoming_links.get(note.id, 0) == 0
        )

        avg_chars = (total_chars / len(all_notes)) if all_notes else 0.0
        unique_tags = [
            TagCount(tag=tag, count=count) for tag, count in tag_counter.most_common()
        ]

        return VaultStats(
            total_notes=len(all_notes),
            inbox_count=inbox_count,
            notes_count=notes_count,
            maps_count=maps_count,
            tags_count=len(tag_counter),
            unique_tags=unique_tags,
            languages=dict(lang_counter),
            orphan_count=orphan_count,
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
