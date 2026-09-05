"""
FastMCP Server implementation for Slipbox Zettelkasten knowledge bases.
Exposes MCP tools and resources for searching, viewing, creating, and updating notes.
"""

from typing import Any, Final

from mcp.server.mcpserver import MCPServer

from slipbox_mcp.config import SlipboxConfig
from slipbox_mcp.exceptions import (
    InvalidQueryError,
    PathTraversalError,
    SlipboxError,
    VaultValidationError,
)
from slipbox_mcp.models import (
    CreateCanvasInput,
    CreateNoteInput,
    LinkNotesInput,
    NoteFolder,
    SearchBlockTarget,
    SearchFilter,
    TagMatchMode,
    UnlinkNotesInput,
    VaultStats,
)
from slipbox_mcp.search import SlipboxSearchEngine
from slipbox_mcp.vault import SlipboxVault

# [Constants & Invariants]

SERVER_NAME: Final[str] = "slipbox-mcp"


# [Public Server Factory]


def create_server(config: SlipboxConfig | None = None) -> MCPServer:
    """Creates and configures the MCP server instance for Slipbox."""
    vault_config = config or SlipboxConfig()
    vault = SlipboxVault(config=vault_config)
    search_engine = SlipboxSearchEngine(vault=vault)

    mcp = MCPServer(name=SERVER_NAME)

    @mcp.tool()
    def search_notes(
        query: str | None = None,
        is_regex: bool = False,
        folder: NoteFolder = NoteFolder.ALL,
        language: str | None = None,
        tags: list[str] | None = None,
        tag_match_mode: TagMatchMode = TagMatchMode.ANY,
        date_from: str | None = None,
        date_to: str | None = None,
        block_target: SearchBlockTarget = SearchBlockTarget.ALL,
        links_to: str | None = None,
        links_from: str | None = None,
        orphans_only: bool = False,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Search Slipbox notes with granular text, regex, metadata, block, and graph filters.

        Args:
            query: Text string or regex pattern to look for.
            is_regex: If True, treats query as a regular expression.
            folder: Target folder: 'inbox', 'notes', 'maps', or 'all'.
            language: Filter by language code (e.g. 'pt', 'en').
            tags: List of tags to filter by.
            tag_match_mode: Match 'any' tag (OR) or 'all' tags (AND).
            date_from: Filter notes created on or after date.
            date_to: Filter notes created on or before date.
            block_target: 'all', 'body_only', 'link_block_only', or 'glossary_block_only'.
            links_to: Find notes linking to this ID or concept (backlinks).
            links_from: Find notes linked by this note ID or path (forward links).
            orphans_only: If True, returns notes with no incoming or outgoing connections.
            limit: Maximum number of results to return.
            offset: Pagination offset.
        """
        if isinstance(folder, str):
            clean_f = folder.lower().strip()
            valid_folders = {f.value for f in NoteFolder}
            if clean_f not in valid_folders:
                return {"error": f"Invalid folder '{folder}'. Allowed folders are: {sorted(valid_folders)}."}
            folder_enum = NoteFolder(clean_f)
        else:
            folder_enum = folder

        if isinstance(block_target, str):
            clean_b = block_target.lower().strip()
            valid_blocks = {b.value for b in SearchBlockTarget}
            if clean_b not in valid_blocks:
                return {"error": f"Invalid block_target '{block_target}'. Allowed block targets are: {sorted(valid_blocks)}."}
            block_enum = SearchBlockTarget(clean_b)
        else:
            block_enum = block_target

        if isinstance(tag_match_mode, str):
            clean_t = tag_match_mode.lower().strip()
            valid_modes = {m.value for m in TagMatchMode}
            if clean_t not in valid_modes:
                return {"error": f"Invalid tag_match_mode '{tag_match_mode}'. Allowed modes are: {sorted(valid_modes)}."}
            tag_mode_enum = TagMatchMode(clean_t)
        else:
            tag_mode_enum = tag_match_mode

        filter_params = SearchFilter(
            query=query,
            is_regex=is_regex,
            folder=folder_enum,
            language=language,
            tags=tags,
            tag_match_mode=tag_mode_enum,
            date_from=date_from,
            date_to=date_to,
            block_target=block_enum,
            links_to=links_to,
            links_from=links_from,
            orphans_only=orphans_only,
            limit=limit,
            offset=offset,
        )

        try:
            results = search_engine.search(filter_params=filter_params)
            return results.model_dump()
        except (InvalidQueryError, ValueError) as exc:
            return {"error": str(exc)}

    @mcp.tool()
    def get_note(identifier: str) -> dict[str, Any]:
        """Fetch a complete note and its structured metadata by ID, filename, or relative path.

        Args:
            identifier: Timestamp ID (AAAAMMDDHHMMSS), filename, or relative path (e.g. 'inbox/note.md').
        """
        try:
            doc = vault.get_note(identifier=identifier)
            if doc is None:
                return {"error": f"Note '{identifier}' not found in Slipbox."}

            return doc.model_dump()
        except (PathTraversalError, ValueError) as exc:
            return {"error": str(exc)}

    @mcp.tool()
    def create_note(
        title: str,
        subtitle: str | None = None,
        body: str = "",
        language: str = "pt",
        tags: list[str] | None = None,
        alias: list[str] | None = None,
        link_block: dict[str, str] | None = None,
        glossary_block: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Create a new note strictly inside inbox/ preserving frontmatter and Zettelkasten structure.

        Args:
            title: Short title of the note for frontmatter and H1.
            subtitle: Optional subtitle to accompany the H1.
            body: Main content prose of the note.
            language: Language code ('pt', 'en', etc.).
            tags: List of taxonomic knowledge tags.
            alias: List of alternative aliases.
            link_block: Dict of connected concepts mapped to descriptions (e.g. {"target": "description"}).
            glossary_block: Dict of vocabulary terms mapped to definitions (e.g. {"term": "definition"}).
        """
        payload = CreateNoteInput(
            title=title,
            subtitle=subtitle,
            body=body,
            language=language,
            tags=tags,
            alias=alias,
            link_block=link_block,
            glossary_block=glossary_block,
        )

        try:
            doc, rel_path = vault.create_note(payload=payload)
            return {
                "success": True,
                "relative_path": rel_path,
                "note": doc.model_dump(),
            }
        except (ValueError, FileExistsError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def link_notes(
        source_id_or_path: str,
        target_slug_or_id: str,
        description: str,
        bidirectional: bool = False,
        block_type: str = "link-block",
    ) -> dict[str, Any]:
        """Link a note to another note or concept placeholder in its backmatter block.

        Args:
            source_id_or_path: Timestamp ID, filename, or relative path of the source note.
            target_slug_or_id: Timestamp ID, filename, or concept placeholder name to link to.
            description: Description or context of the connection.
            bidirectional: If True, also adds a reverse link to the target note (if it exists).
            block_type: Backmatter block to target ('link-block' or 'glossary-block').
        """
        payload = LinkNotesInput(
            source_id_or_path=source_id_or_path,
            target_slug_or_id=target_slug_or_id,
            description=description,
            bidirectional=bidirectional,
            block_type=block_type,
        )
        try:
            doc = vault.link_notes(payload=payload)
            return {
                "success": True,
                "relative_path": doc.relative_path,
                "note": doc.model_dump(),
            }
        except (ValueError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def unlink_notes(
        source_id_or_path: str,
        target_slug_or_id: str,
        bidirectional: bool = False,
        block_type: str = "link-block",
    ) -> dict[str, Any]:
        """Remove a link to a target note or concept placeholder from a note's backmatter block.

        Args:
            source_id_or_path: Timestamp ID, filename, or relative path of the source note.
            target_slug_or_id: Timestamp ID, filename, or concept placeholder to unlink.
            bidirectional: If True, also removes reverse link from target note (if it exists).
            block_type: Backmatter block to target ('link-block' or 'glossary-block').
        """
        payload = UnlinkNotesInput(
            source_id_or_path=source_id_or_path,
            target_slug_or_id=target_slug_or_id,
            bidirectional=bidirectional,
            block_type=block_type,
        )
        try:
            doc = vault.unlink_notes(payload=payload)
            return {
                "success": True,
                "relative_path": doc.relative_path,
                "note": doc.model_dump(),
            }
        except (ValueError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def promote_note(
        note_id_or_path: str = "",
        identifier: str | None = None,
    ) -> dict[str, Any]:
        """Promote a note from inbox/ to notes/ with permanent note integrity validation.

        Args:
            note_id_or_path: Timestamp ID, filename, or relative path in inbox/.
            identifier: Optional alias for note_id_or_path.
        """
        target_id = (note_id_or_path or identifier or "").strip()
        if not target_id:
            return {"success": False, "error": "promote_note requires 'note_id_or_path'."}

        try:
            doc = vault.promote_note(note_id_or_path=target_id)
            return {
                "success": True,
                "relative_path": doc.relative_path,
                "validation_errors": doc.validation_errors,
                "note": doc.model_dump(),
            }
        except VaultValidationError as exc:
            return {
                "success": False,
                "error": str(exc),
                "validation_errors": exc.errors,
            }
        except (SlipboxError, ValueError, FileExistsError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def demote_note(
        note_id_or_path: str = "",
        identifier: str | None = None,
    ) -> dict[str, Any]:
        """Demote a permanent note from notes/ back to inbox/ for drafting or revision.

        Args:
            note_id_or_path: Timestamp ID, filename, or relative path in notes/.
            identifier: Optional alias for note_id_or_path.
        """
        target_id = (note_id_or_path or identifier or "").strip()
        if not target_id:
            return {"success": False, "error": "demote_note requires 'note_id_or_path'."}

        try:
            doc = vault.demote_note(note_id_or_path=target_id)
            return {
                "success": True,
                "relative_path": doc.relative_path,
                "note": doc.model_dump(),
            }
        except (SlipboxError, ValueError, FileExistsError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def create_canvas(
        title: str,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]] | None = None,
        language: str = "pt",
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        """Create an Obsidian JSON Canvas 1.0 map inside maps/ folder.

        Args:
            title: Human-readable title of the canvas.
            nodes: List of node dicts conforming to JSON Canvas 1.0 spec (id, type, x, y, width, height, etc.).
            edges: Optional list of edge dicts conforming to JSON Canvas 1.0 spec (id, fromNode, toNode, etc.).
            language: Language code.
            tags: Optional tags for the canvas.
        """
        payload = CreateCanvasInput(
            title=title,
            nodes=nodes,
            edges=edges,
            language=language,
            tags=tags,
        )
        try:
            doc, rel_path = vault.create_canvas(payload=payload)
            return {
                "success": True,
                "relative_path": rel_path,
                "canvas": doc.model_dump(exclude_none=True),
            }
        except (ValueError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def list_tags(include_counts: bool = False) -> list[dict[str, Any]]:
        """List all unique tags across the Slipbox, optionally including occurrence frequencies.

        Args:
            include_counts: If True, includes frequency counts for each tag. Defaults to False.
        """
        tags = vault.list_all_tags()
        if include_counts:
            return [{"tag": t.tag, "count": t.count} for t in tags]
        return [{"tag": t.tag} for t in tags]

    @mcp.tool()
    def get_vault_stats() -> VaultStats:
        """Get overview statistics for the Slipbox vault."""
        return vault.get_vault_stats()

    @mcp.tool()
    def lint_note(
        note_id_or_path: str = "",
        all_notes: bool = False,
        folder: NoteFolder = NoteFolder.ALL,
        identifier: str | None = None,
    ) -> dict[str, Any]:
        """Validate note integrity against Zettelkasten rules (frontmatter, ID/date, backmatter, markdown).

        Args:
            note_id_or_path: Timestamp ID, filename, or relative path of note to lint.
            all_notes: If True, lints all notes in the vault and returns a summary report.
            folder: Target folder if linting all notes ('inbox', 'notes', 'archive', 'all').
            identifier: Optional alias for note_id_or_path.
        """
        target = (note_id_or_path or identifier or "").strip()
        try:
            return vault.lint_note(note_id_or_path=target, all_notes=all_notes, folder=folder)
        except (SlipboxError, ValueError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def get_backlinks(
        note_id_or_path: str = "",
        identifier: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve all incoming links (backlinks) pointing to this note from across the vault.

        Args:
            note_id_or_path: Timestamp ID, filename, or relative path of the note.
            identifier: Optional alias for note_id_or_path.
        """
        target = (note_id_or_path or identifier or "").strip()
        if not target:
            return {"success": False, "error": "get_backlinks requires 'note_id_or_path'."}

        try:
            backlinks = vault.get_backlinks(note_id_or_path=target)
            return {
                "success": True,
                "note_identifier": target,
                "count": len(backlinks),
                "backlinks": [b.model_dump() for b in backlinks],
            }
        except (SlipboxError, ValueError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def get_outgoing_links(
        note_id_or_path: str = "",
        identifier: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve all outgoing links and concept placeholders referenced by this note.

        Args:
            note_id_or_path: Timestamp ID, filename, or relative path of the note.
            identifier: Optional alias for note_id_or_path.
        """
        target = (note_id_or_path or identifier or "").strip()
        if not target:
            return {"success": False, "error": "get_outgoing_links requires 'note_id_or_path'."}

        try:
            outgoing = vault.get_outgoing_links(note_id_or_path=target)
            return {
                "success": True,
                "note_identifier": target,
                "count": len(outgoing),
                "outgoing_links": [o.model_dump() for o in outgoing],
            }
        except (SlipboxError, ValueError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def rename_note(
        new_title: str,
        note_id_or_path: str = "",
        new_slug: str | None = None,
        update_references: bool = True,
        identifier: str | None = None,
    ) -> dict[str, Any]:
        """Rename a note title and slug while preserving its immutable timestamp ID.

        Optionally refactors all wikilinks referencing the old slug/title across other vault notes
        and JSON canvas maps.

        Args:
            new_title: New human-readable title for the note.
            note_id_or_path: Timestamp ID, filename, or relative path of the note to rename.
            new_slug: Optional explicit kebab-case slug. Defaults to slug generated from new_title.
            update_references: If True, automatically updates wikilinks across other notes. Defaults to True.
            identifier: Optional alias for note_id_or_path.
        """
        target = (note_id_or_path or identifier or "").strip()
        if not target:
            return {"success": False, "error": "rename_note requires 'note_id_or_path'."}

        try:
            doc = vault.rename_note(
                note_id_or_path=target,
                new_title=new_title,
                new_slug=new_slug,
                update_references=update_references,
            )
            return {
                "success": True,
                "relative_path": doc.relative_path,
                "note": doc.model_dump(),
            }
        except (SlipboxError, ValueError, FileExistsError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def archive_note(
        note_id_or_path: str = "",
        identifier: str | None = None,
    ) -> dict[str, Any]:
        """Move a note from inbox/ or notes/ into the archive/ directory.

        Args:
            note_id_or_path: Timestamp ID, filename, or relative path of note to archive.
            identifier: Optional alias for note_id_or_path.
        """
        target = (note_id_or_path or identifier or "").strip()
        if not target:
            return {"success": False, "error": "archive_note requires 'note_id_or_path'."}

        try:
            doc = vault.archive_note(note_id_or_path=target)
            return {
                "success": True,
                "relative_path": doc.relative_path,
                "note": doc.model_dump(),
            }
        except (SlipboxError, ValueError, FileExistsError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def unarchive_note(
        note_id_or_path: str = "",
        destination_folder: str = "inbox",
        identifier: str | None = None,
    ) -> dict[str, Any]:
        """Restore an archived note from archive/ back to inbox/ or notes/.

        Args:
            note_id_or_path: Timestamp ID, filename, or relative path of archived note.
            destination_folder: Destination folder ('inbox' or 'notes'). Defaults to 'inbox'.
            identifier: Optional alias for note_id_or_path.
        """
        target = (note_id_or_path or identifier or "").strip()
        if not target:
            return {"success": False, "error": "unarchive_note requires 'note_id_or_path'."}

        try:
            doc = vault.unarchive_note(
                note_id_or_path=target,
                destination_folder=destination_folder,
            )
            return {
                "success": True,
                "relative_path": doc.relative_path,
                "note": doc.model_dump(),
            }
        except (SlipboxError, ValueError, FileExistsError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.resource("slipbox://notes/{note_id}")
    def get_note_resource(note_id: str) -> str:
        """Resource providing raw Markdown content for a note in notes/."""
        doc = vault.get_note(identifier=note_id)
        if doc:
            return doc.raw_content
        return f"Note '{note_id}' not found."

    @mcp.resource("slipbox://inbox/{note_id}")
    def get_inbox_resource(note_id: str) -> str:
        """Resource providing raw Markdown content for a note in inbox/."""
        doc = vault.get_note(identifier=note_id)
        if doc:
            return doc.raw_content
        return f"Inbox note '{note_id}' not found."

    @mcp.resource("slipbox://canvas/{canvas_id}")
    def get_canvas_resource(canvas_id: str) -> str:
        """Resource providing raw JSON Canvas content for a map in maps/."""
        content = vault.get_canvas_content(identifier=canvas_id)
        if content:
            return content
        return f"Canvas '{canvas_id}' not found."

    @mcp.resource("slipbox://archive/{note_id}")
    def get_archive_resource(note_id: str) -> str:
        """Resource providing raw Markdown content for a note in archive/."""
        doc = vault.get_note(identifier=note_id)
        if doc:
            return doc.raw_content
        return f"Archived note '{note_id}' not found."

    return mcp


__all__: Final[list[str]] = [
    "SERVER_NAME",
    "create_server",
]
