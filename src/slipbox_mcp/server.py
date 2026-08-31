"""
FastMCP Server implementation for Slipbox Zettelkasten knowledge bases.
Exposes MCP tools and resources for searching, viewing, creating, and updating notes.
"""

from typing import Any, Final

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:
    from mcp.server.fastmcp import FastMCP as MCPServer

from slipbox_mcp.config import SlipboxConfig
from slipbox_mcp.models import (
    CreateNoteInput,
    NoteFolder,
    SearchBlockTarget,
    SearchFilter,
    TagCount,
    TagMatchMode,
    UpdateNoteInput,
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
        folder: str = "all",
        lang: str | None = None,
        tags: list[str] | None = None,
        tag_match_mode: str = "any",
        date_from: str | None = None,
        date_to: str | None = None,
        block_target: str = "all",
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
            folder: Target folder ('inbox', 'notes', 'maps', 'all').
            lang: Filter by language code (e.g. 'pt', 'en').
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
        folder_enum = (
            NoteFolder(folder.lower().strip())
            if folder in NoteFolder.__members__.values()
            else NoteFolder.ALL
        )
        tag_mode_enum = (
            TagMatchMode.ALL if tag_match_mode.lower() == "all" else TagMatchMode.ANY
        )
        block_enum = (
            SearchBlockTarget(block_target.lower().strip())
            if block_target in SearchBlockTarget.__members__.values()
            else SearchBlockTarget.ALL
        )

        filter_params = SearchFilter(
            query=query,
            is_regex=is_regex,
            folder=folder_enum,
            lang=lang,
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

        results = search_engine.search(filter_params=filter_params)
        return results.model_dump()

    @mcp.tool()
    def get_note(identifier: str) -> dict[str, Any]:
        """Fetch a complete note and its structured metadata by ID, filename, or relative path.

        Args:
            identifier: Timestamp ID (AAAAMMDDHHMMSS), filename, or relative path (e.g. 'inbox/note.md').
        """
        doc = vault.get_note(identifier=identifier)
        if doc is None:
            return {"error": f"Note '{identifier}' not found in Slipbox."}

        return doc.model_dump()

    @mcp.tool()
    def create_note(
        title: str,
        subtitle: str | None = None,
        body: str = "",
        folder: str = "inbox",
        lang: str = "pt",
        tags: list[str] | None = None,
        alias: list[str] | None = None,
        link_block: list[str] | str | None = None,
        glossary_block: list[str] | str | None = None,
        id: str | None = None,
        slug: str | None = None,
        overwrite: bool = False,
    ) -> dict[str, Any]:
        """Create a new note in the Slipbox preserving frontmatter and Zettelkasten structure.

        Args:
            title: Short title of the note for frontmatter and H1.
            subtitle: Optional subtitle to accompany the H1.
            body: Main content prose of the note.
            folder: Destination folder ('inbox' or 'notes').
            lang: Language code ('pt', 'en', etc.).
            tags: List of taxonomic knowledge tags.
            alias: List of alternative aliases.
            link_block: List or text of connected concepts ([[wikilinks]]).
            glossary_block: List or text of glossary entries.
            id: Custom 14-digit timestamp ID (auto-generated if omitted).
            slug: Custom kebab-case slug (auto-generated from title if omitted).
            overwrite: If True, allows overwriting an existing file.
        """
        payload = CreateNoteInput(
            title=title,
            subtitle=subtitle,
            body=body,
            folder=folder,
            lang=lang,
            tags=tags,
            alias=alias,
            link_block=link_block,
            glossary_block=glossary_block,
            id=id,
            slug=slug,
            overwrite=overwrite,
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
    def update_note(
        note_id_or_path: str,
        title: str | None = None,
        subtitle: str | None = None,
        body: str | None = None,
        append_body: str | None = None,
        tags: list[str] | None = None,
        append_tags: list[str] | None = None,
        alias: list[str] | None = None,
        lang: str | None = None,
        link_block: list[str] | str | None = None,
        append_links: list[str] | None = None,
        glossary_block: list[str] | str | None = None,
        append_glossary: list[str] | None = None,
    ) -> dict[str, Any]:
        """Update an existing note while preserving its frontmatter and block integrity.

        Args:
            note_id_or_path: Timestamp ID, filename, or relative path of the note to edit.
            title: Updated title.
            subtitle: Updated subtitle.
            body: Replaces existing body.
            append_body: Appends text to existing body.
            tags: Replaces tags list.
            append_tags: Adds new tags to existing tags.
            alias: Replaces alias list.
            lang: Updated language code.
            link_block: Replaces link-block.
            append_links: Appends new items to link-block.
            glossary_block: Replaces glossary-block.
            append_glossary: Appends new items to glossary-block.
        """
        payload = UpdateNoteInput(
            note_id_or_path=note_id_or_path,
            title=title,
            subtitle=subtitle,
            body=body,
            append_body=append_body,
            tags=tags,
            append_tags=append_tags,
            alias=alias,
            lang=lang,
            link_block=link_block,
            append_links=append_links,
            glossary_block=glossary_block,
            append_glossary=append_glossary,
        )

        try:
            doc = vault.update_note(payload=payload)
            return {
                "success": True,
                "relative_path": doc.relative_path,
                "note": doc.model_dump(),
            }
        except (ValueError, FileExistsError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def promote_note(
        note_id_or_path: str,
        overwrite: bool = False,
    ) -> dict[str, Any]:
        """Promote a note from inbox/ to notes/ with permanent note integrity validation.

        Args:
            note_id_or_path: Timestamp ID, filename, or relative path in inbox/.
            overwrite: If True, allows overwriting in notes/.
        """
        try:
            doc = vault.promote_note(
                note_id_or_path=note_id_or_path,
                overwrite=overwrite,
            )
            return {
                "success": True,
                "relative_path": doc.relative_path,
                "validation_errors": doc.validation_errors,
                "note": doc.model_dump(),
            }
        except (ValueError, FileExistsError, FileNotFoundError, OSError) as exc:
            return {"success": False, "error": str(exc)}

    @mcp.tool()
    def list_tags() -> list[TagCount]:
        """List all unique tags across the Slipbox with their occurrence frequencies."""
        return vault.list_all_tags()

    @mcp.tool()
    def get_vault_stats() -> VaultStats:
        """Get overview statistics for the Slipbox vault."""
        return vault.get_vault_stats()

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

    return mcp


__all__: Final[list[str]] = [
    "SERVER_NAME",
    "create_server",
]
