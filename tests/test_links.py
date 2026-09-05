"""
Tests for backlinks and outgoing links tools and database queries.
"""

from pathlib import Path
from typing import Any

import pytest

from slipbox_mcp.config import SlipboxConfig
from slipbox_mcp.server import create_server
from slipbox_mcp.vault import SlipboxVault


def test_vault_get_outgoing_links(vault: SlipboxVault) -> None:
    # Note B has 5 links in link_block and 5 in glossary
    outgoing = vault.get_outgoing_links(note_id_or_path="20260530121138")
    assert len(outgoing) >= 5

    targets = {link.target_ref for link in outgoing}
    assert "20260530121554.estado" in targets
    assert any(not link.is_resolved for link in outgoing)


def test_vault_get_backlinks(vault: SlipboxVault) -> None:
    # Note B links to Note A (20260530121554)
    backlinks = vault.get_backlinks(note_id_or_path="20260530121554")
    assert len(backlinks) >= 1

    source_ids = {link.source_id for link in backlinks}
    assert "20260530121138" in source_ids


def test_vault_get_backlinks_empty_for_isolated_note(vault: SlipboxVault) -> None:
    backlinks = vault.get_backlinks(note_id_or_path="20260601090000")
    assert len(backlinks) == 0


@pytest.mark.asyncio
async def test_mcp_links_tools_execution(temp_vault_dir: Path) -> None:
    config = SlipboxConfig(root_path=temp_vault_dir)
    server = create_server(config=config)

    # Outgoing links tool
    outgoing_res: Any = await server.call_tool(
        name="get_outgoing_links",
        arguments={"note_id_or_path": "20260530121138"},
    )
    assert len(outgoing_res.content) > 0
    out_text = outgoing_res.content[0].text
    assert "20260530121554.estado" in out_text

    # Backlinks tool
    backlinks_res: Any = await server.call_tool(
        name="get_backlinks",
        arguments={"note_id_or_path": "20260530121554"},
    )
    assert len(backlinks_res.content) > 0
    back_text = backlinks_res.content[0].text
    assert "20260530121138" in back_text
