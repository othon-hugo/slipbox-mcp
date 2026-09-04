"""
Tests for FastMCP server endpoints and tool execution.
"""

from pathlib import Path
from typing import Any

import pytest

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
