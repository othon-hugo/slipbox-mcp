"""MCP server instructions and native workflow prompts backed by packaged vault-kit."""

from __future__ import annotations

from typing import Final

from mcp.server.mcpserver import MCPServer

from slipbox.infrastructure.assets.loader import VaultKitAssetLoader

SLIPBOX_SERVER_INSTRUCTIONS: Final[str] = (
    "Slipbox MCP manages a Zettelkasten knowledge vault with executable domain invariants.\n"
    "Operating discipline:\n"
    "- Use Slipbox MCP tools for all vault discovery, inspection, editing, auditing, and lifecycle transitions instead of shell scripts.\n"
    "- Prefer batch tools (add_note_links, add_glossary_terms, audit_notes, promote_notes) over single-item loops.\n"
    "- Prefer inspect_note(identifier, section_heading=...) + replace_section(...) over full read_note + update_body.\n"
    "- Keep search_notes(..., include_abstract=False) during initial reconnaissance.\n"
    "- Create all new notes in inbox/ via create_note; promote to notes/ only when PermanentNotePolicy passes.\n"
    "- Keep prose free of inline wikilinks or Markdown links (backmatter-only links in column-0 %% link-block / %% glossary-block).\n"
    "- Use zero emojis across notes, frontmatter, backmatter, canvases, and responses.\n"
    "- Use the built-in MCP prompts (slipbox_note_authoring, slipbox_note_deepening, slipbox_note_proposal, slipbox_note_review) for full workflows."
)

__all__ = [
    "SLIPBOX_SERVER_INSTRUCTIONS",
    "register_workflow_prompts",
]


def register_workflow_prompts(
    server: MCPServer,
    asset_loader: VaultKitAssetLoader,
) -> None:
    """Registers the four packaged vault-kit workflows as native MCP Prompts."""
    if asset_loader is None:
        raise TypeError("register_workflow_prompts: 'asset_loader' cannot be None.")

    _register_authoring_prompt(server=server, asset_loader=asset_loader)
    _register_deepening_prompt(server=server, asset_loader=asset_loader)
    _register_proposal_prompt(server=server, asset_loader=asset_loader)
    _register_review_prompt(server=server, asset_loader=asset_loader)


def _register_authoring_prompt(server: MCPServer, asset_loader: VaultKitAssetLoader) -> None:
    @server.prompt(
        name="slipbox_note_authoring",
        title="Slipbox Note Authoring Workflow",
        description="Workflow for atomicity triage, epistemic de-biasing, 4-tier reconnaissance, and authoring atomic Zettelkasten notes.",
    )
    def slipbox_note_authoring(topic: str = "") -> str:
        body = asset_loader.get_workflow_body(workflow_name="slipbox-note-authoring")
        return _append_context_line(body=body, label="Target Concept / Topic", value=topic)


def _register_deepening_prompt(server: MCPServer, asset_loader: VaultKitAssetLoader) -> None:
    @server.prompt(
        name="slipbox_note_deepening",
        title="Slipbox Note Deepening Workflow",
        description="Workflow for diagnosing shallow or teleological notes and deepening them to reference architectural depth.",
    )
    def slipbox_note_deepening(identifier: str = "") -> str:
        body = asset_loader.get_workflow_body(workflow_name="slipbox-note-deepening")
        return _append_context_line(body=body, label="Target Note Identifier", value=identifier)


def _register_proposal_prompt(server: MCPServer, asset_loader: VaultKitAssetLoader) -> None:
    @server.prompt(
        name="slipbox_note_proposal",
        title="Slipbox Note Proposal Workflow",
        description="Workflow for auditing vault domain coverage, proposing atomic note roadmaps, and mapping concept graphs.",
    )
    def slipbox_note_proposal(domain: str = "") -> str:
        body = asset_loader.get_workflow_body(workflow_name="slipbox-note-proposal")
        return _append_context_line(body=body, label="Target Domain", value=domain)


def _register_review_prompt(server: MCPServer, asset_loader: VaultKitAssetLoader) -> None:
    @server.prompt(
        name="slipbox_note_review",
        title="Slipbox Note Review Workflow",
        description="Workflow for batch-auditing vault notes, fixing broken references, reconciling duplicates, and promoting compliant drafts.",
    )
    def slipbox_note_review(folder: str = "inbox") -> str:
        body = asset_loader.get_workflow_body(workflow_name="slipbox-note-review")
        return _append_context_line(body=body, label="Target Folder Scope", value=folder)


def _append_context_line(body: str, label: str, value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        return body

    return f"{body}\n\n---\n\n{label}: {cleaned}"
