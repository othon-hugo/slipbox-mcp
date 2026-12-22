"""End-to-end tests for MCP server instructions and native workflow prompts."""

from __future__ import annotations

from pathlib import Path

import pytest
from mcp.types import GetPromptResult

from slipbox.infrastructure.config import SlipboxConfig
from slipbox.interfaces.mcp.server import create_mcp_server


@pytest.mark.asyncio
async def test_mcp_server_exposes_instructions_and_four_workflow_prompts(tmp_path: Path) -> None:
    # Arrange
    config = SlipboxConfig(vault_root=tmp_path / "vault")
    server = create_mcp_server(config=config)

    # Act
    prompts = await server.list_prompts()
    prompt_names = {prompt.name for prompt in prompts}
    authoring_result = await server.get_prompt("slipbox_note_authoring", {"topic": "Consensus"})

    # Assert
    assert server.instructions is not None
    assert "PermanentNotePolicy" in server.instructions
    assert prompt_names == {
        "slipbox_note_authoring",
        "slipbox_note_deepening",
        "slipbox_note_proposal",
        "slipbox_note_review",
    }
    assert isinstance(authoring_result, GetPromptResult)
    assert len(authoring_result.messages) == 1
    first_content = authoring_result.messages[0].content
    assert hasattr(first_content, "text")
    assert "Workflow: Note Authoring" in first_content.text
    assert "Target Concept / Topic: Consensus" in first_content.text
