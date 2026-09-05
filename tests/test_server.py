"""
Tests for FastMCP server endpoints and tool execution.
"""

from pathlib import Path
from typing import Any

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from slipbox_mcp.config import SlipboxConfig
from slipbox_mcp.server import create_server


@pytest.fixture
def mcp_server(temp_vault_dir: Path) -> Any:
    config = SlipboxConfig(root_path=temp_vault_dir)
    return create_server(config=config)


@pytest.mark.asyncio
async def test_create_server_initializes_tools_and_resources(mcp_server: Any) -> None:
    # Arrange & Act
    tools = await mcp_server.list_tools()
    tool_names = {tool.name for tool in tools}

    # Assert
    assert "search_notes" in tool_names
    assert "get_note" in tool_names
    assert "create_note" in tool_names
    assert "link_notes" in tool_names
    assert "unlink_notes" in tool_names
    assert "promote_note" in tool_names
    assert "create_canvas" in tool_names
    assert "list_tags" in tool_names
    assert "get_vault_stats" in tool_names
    assert "update_note" not in tool_names


@pytest.mark.asyncio
async def test_search_notes_tool_returns_matching_results(mcp_server: Any) -> None:
    # Arrange & Act
    result = await mcp_server.call_tool(
        name="search_notes",
        arguments={"query": "Estado", "folder": "all"},
    )

    # Assert
    assert hasattr(result, "content")
    assert len(result.content) > 0
    content_text = result.content[0].text
    assert "20260530121554" in content_text


@pytest.mark.asyncio
async def test_create_and_get_note_tools_execute_successfully(mcp_server: Any) -> None:
    # Arrange
    create_args = {
        "title": "Nova Nota MCP",
        "subtitle": "Testando Servidor FastMCP",
        "body": "Conteudo da nova nota criada via MCP.",
        "tags": ["teste", "mcp"],
        "link_block": {"20260530121554.estado": "relacao de teste"},
    }

    # Act
    create_result = await mcp_server.call_tool(
        name="create_note",
        arguments=create_args,
    )
    assert len(create_result.content) > 0
    assert "success" in create_result.content[0].text

    get_result = await mcp_server.call_tool(
        name="get_note",
        arguments={"identifier": "Nova Nota MCP"},
    )

    # Assert
    assert len(get_result.content) > 0
    assert "Nova Nota MCP" in get_result.content[0].text


@pytest.mark.asyncio
async def test_link_and_unlink_notes_tools_execute_successfully(mcp_server: Any) -> None:
    # Arrange & Act: link
    link_result = await mcp_server.call_tool(
        name="link_notes",
        arguments={
            "source_id_or_path": "20260530121138",
            "target_slug_or_id": "Conceito Novo",
            "description": "conexao de teste",
        },
    )
    assert len(link_result.content) > 0
    assert "success" in link_result.content[0].text
    assert "Conceito Novo" in link_result.content[0].text

    # Act: unlink
    unlink_result = await mcp_server.call_tool(
        name="unlink_notes",
        arguments={
            "source_id_or_path": "20260530121138",
            "target_slug_or_id": "Conceito Novo",
        },
    )
    assert len(unlink_result.content) > 0
    assert "success" in unlink_result.content[0].text


@pytest.mark.asyncio
async def test_create_canvas_tool_executes_successfully(mcp_server: Any) -> None:
    # Arrange & Act
    canvas_result = await mcp_server.call_tool(
        name="create_canvas",
        arguments={
            "title": "Mapa de Estudo",
            "nodes": [
                {"id": "n1", "type": "text", "text": "Topico 1", "x": 0, "y": 0, "width": 200, "height": 100},
            ],
        },
    )

    # Assert
    assert len(canvas_result.content) > 0
    assert "maps/" in canvas_result.content[0].text
    assert ".canvas" in canvas_result.content[0].text


@pytest.mark.asyncio
async def test_list_tags_and_get_vault_stats_tools_execute_successfully(
    mcp_server: Any,
) -> None:
    # Arrange & Act: list_tags default (no counts)
    tags_default_result = await mcp_server.call_tool(
        name="list_tags",
        arguments={},
    )
    # list_tags with counts
    tags_counted_result = await mcp_server.call_tool(
        name="list_tags",
        arguments={"include_counts": True},
    )
    stats_result = await mcp_server.call_tool(
        name="get_vault_stats",
        arguments={},
    )

    # Assert
    assert len(tags_default_result.content) > 0
    assert "direito-administrativo" in tags_default_result.content[0].text
    # In default mode, 'count' should not appear in items
    assert '"count"' not in tags_default_result.content[0].text

    assert len(tags_counted_result.content) > 0
    assert '"count"' in tags_counted_result.content[0].text

    assert len(stats_result.content) > 0
    assert "total_notes" in stats_result.content[0].text


@pytest.mark.asyncio
async def test_search_notes_input_validation_errors(mcp_server: Any) -> None:
    # Test invalid folder raises ToolError from FastMCP enum validation
    with pytest.raises(ToolError, match="folder"):
        await mcp_server.call_tool(
            name="search_notes",
            arguments={"folder": "non_existent_folder"},
        )

    # Test invalid block_target raises ToolError
    with pytest.raises(ToolError, match="block_target"):
        await mcp_server.call_tool(
            name="search_notes",
            arguments={"block_target": "invalid_block"},
        )

    # Test invalid tag_match_mode raises ToolError
    with pytest.raises(ToolError, match="tag_match_mode"):
        await mcp_server.call_tool(
            name="search_notes",
            arguments={"tag_match_mode": "exclusive_or"},
        )


@pytest.mark.asyncio
async def test_search_notes_language_filter(mcp_server: Any) -> None:
    # Act: Search specifically for English notes
    en_result = await mcp_server.call_tool(
        name="search_notes",
        arguments={"language": "en"},
    )
    # Act: Search specifically for Portuguese notes
    pt_result = await mcp_server.call_tool(
        name="search_notes",
        arguments={"language": "pt"},
    )

    # Assert
    assert len(en_result.content) > 0
    assert "Distributed Locking" in en_result.content[0].text
    assert "Estado" not in en_result.content[0].text

    assert len(pt_result.content) > 0
    assert "Estado" in pt_result.content[0].text
    assert "Distributed Locking" not in pt_result.content[0].text


@pytest.mark.asyncio
async def test_link_and_unlink_reject_all_and_invalid_block_types(
    mcp_server: Any,
) -> None:
    # Attempting to use 'all' in link_notes must fail with descriptive error
    link_all_res = await mcp_server.call_tool(
        name="link_notes",
        arguments={
            "source_id_or_path": "20260530121138",
            "target_slug_or_id": "Conceito Novo",
            "description": "conexao de teste",
            "block_type": "all",
        },
    )
    assert len(link_all_res.content) > 0
    assert "success" in link_all_res.content[0].text
    assert "false" in link_all_res.content[0].text.lower()
    assert "Invalid block_type 'all'" in link_all_res.content[0].text

    # Attempting to use 'all' in unlink_notes must fail with descriptive error
    unlink_all_res = await mcp_server.call_tool(
        name="unlink_notes",
        arguments={
            "source_id_or_path": "20260530121138",
            "target_slug_or_id": "Conceito Novo",
            "block_type": "all",
        },
    )
    assert len(unlink_all_res.content) > 0
    assert "success" in unlink_all_res.content[0].text
    assert "false" in unlink_all_res.content[0].text.lower()
    assert "Invalid block_type 'all'" in unlink_all_res.content[0].text


@pytest.mark.asyncio
async def test_promote_note_integrity_validation(mcp_server: Any) -> None:
    # 20260601090000 is the orphan note in inbox/ with minimal content
    promote_res = await mcp_server.call_tool(
        name="promote_note",
        arguments={
            "note_id_or_path": "20260601090000",
        },
    )
    assert len(promote_res.content) > 0
    text = promote_res.content[0].text
    assert "success" in text
    assert "validation_errors" in text


@pytest.mark.asyncio
async def test_demote_note_tool(mcp_server: Any) -> None:
    # 20260530121554 is in notes/
    demote_res = await mcp_server.call_tool(
        name="demote_note",
        arguments={
            "note_id_or_path": "20260530121554",
        },
    )
    assert len(demote_res.content) > 0
    text = demote_res.content[0].text
    assert "success" in text
    assert "inbox/20260530121554.estado.md" in text


@pytest.mark.asyncio
async def test_server_resources_read_content(mcp_server: Any) -> None:
    # 1. Read note in notes/
    note_resource = await mcp_server.read_resource("slipbox://notes/20260530121554")
    assert note_resource is not None
    assert "Estado" in str(note_resource)

    # 2. Read note in inbox/
    inbox_resource = await mcp_server.read_resource("slipbox://inbox/20260530121138")
    assert inbox_resource is not None
    assert "Aparato Estatal" in str(inbox_resource)

    # 3. Read non-existent note
    missing_resource = await mcp_server.read_resource("slipbox://notes/99999999999999")
    assert "not found" in str(missing_resource).lower()
