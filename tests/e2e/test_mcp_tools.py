"""End-to-end integration tests for the Slipbox FastMCP server and tool catalog."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from slipbox.infrastructure.config import SlipboxConfig
from slipbox.interfaces.mcp.server import create_mcp_server


@pytest.mark.asyncio
async def test_mcp_server_full_workflow(tmp_path: Path) -> None:
    # 1. Initialize server with isolated temporary vault
    config = SlipboxConfig(vault_root=tmp_path / "test_vault")
    server = create_mcp_server(config=config)

    # 2. Check that all tools are registered
    tools = await server.list_tools()
    tool_names = [t.name for t in tools]
    assert "create_note" in tool_names
    assert "promote_note" in tool_names
    assert "demote_note" in tool_names
    assert "archive_note" in tool_names
    assert "unarchive_note" in tool_names
    assert "rename_note_slug" in tool_names
    assert "update_title" in tool_names
    assert "update_abstract" in tool_names
    assert "update_body" in tool_names
    assert "add_note_link" in tool_names
    assert "remove_note_link" in tool_names
    assert "add_glossary_term" in tool_names
    assert "remove_glossary_term" in tool_names
    assert "read_note" in tool_names
    assert "inspect_note" in tool_names
    assert "trace_connections" in tool_names
    assert "audit_note" in tool_names
    assert "normalize_note" in tool_names
    assert "create_canvas" in tool_names
    assert "search_notes" in tool_names
    assert "inspect_vault_health" in tool_names

    # 3. Create a note via create_note
    create_call = await server.call_tool(
        "create_note",
        {
            "title": "Soberania",
            "subtitle": "Conceito Geral",
            "abstract": "Conceito juridico de poder supremo e originario de auto-organizacao e autodeterminacao estatal plena.",
            "body": "Prosa sobre o conceito fundamental da soberania estatal na modernidade politica.",
            "language": "pt",
            "tags": ["direito", "politica"],
        },
    )
    assert not create_call.is_error
    create_res = create_call.structured_content
    assert create_res["success"] is True
    note_id = create_res["data"]["id"]
    slug = create_res["data"]["slug"]
    assert slug == "soberania"
    assert create_res["data"]["folder"] == "inbox"

    # 4. Read note via read_note
    read_call = await server.call_tool("read_note", {"identifier": note_id})
    assert not read_call.is_error
    assert read_call.structured_content["success"] is True
    assert read_call.structured_content["data"]["title"] == "Soberania"

    # 5. Granular update: update_title
    up_title = await server.call_tool("update_title", {"identifier": note_id, "new_title": "Soberania Estatal"})
    assert not up_title.is_error
    assert up_title.structured_content["data"]["title"] == "Soberania Estatal"

    # 6. Granular update: update_abstract
    new_abs = "Resumo reformulado sobre a soberania estatal e o poder constituinte originario no direito moderno publico."
    up_abs = await server.call_tool("update_abstract", {"identifier": note_id, "new_abstract": new_abs})
    assert not up_abs.is_error
    assert up_abs.structured_content["success"] is True
    assert up_abs.structured_content["data"]["abstract"] == new_abs

    # 7. Add links and glossary terms
    add_link = await server.call_tool(
        "add_note_link",
        {
            "identifier": note_id,
            "target": "20260530121500.estado",
            "description": "relacao com estado",
        },
    )
    assert not add_link.is_error
    assert len(add_link.structured_content["data"]["link_entries"]) == 1

    add_term = await server.call_tool(
        "add_glossary_term",
        {
            "identifier": note_id,
            "term": "[[Poder Originario]]",
            "definition": "Poder que nao deriva de nenhum outro e inaugura a ordem constitucional.",
        },
    )
    assert not add_term.is_error
    assert len(add_term.structured_content["data"]["glossary_entries"]) == 1

    # 8. Structural inspection via inspect_note
    inspect_call = await server.call_tool(
        "inspect_note",
        {"identifier": note_id, "fields": ["headings", "links", "glossary"]},
    )
    assert not inspect_call.is_error
    assert len(inspect_call.structured_content["data"]["links"]) == 1
    assert len(inspect_call.structured_content["data"]["glossary"]) == 1

    # 9. Audit note
    audit_call = await server.call_tool("audit_note", {"identifier": note_id})
    assert not audit_call.is_error
    assert "violations" in audit_call.structured_content["data"]

    # 10. Trace connections
    trace_call = await server.call_tool("trace_connections", {"identifier": note_id})
    assert not trace_call.is_error
    assert trace_call.structured_content["data"]["outgoing_count"] == 1

    # 11. Normalize note
    norm_call = await server.call_tool("normalize_note", {"identifier": note_id})
    assert not norm_call.is_error
    assert norm_call.structured_content["success"] is True

    # 12. Create Canvas
    canvas_call = await server.call_tool(
        "create_canvas",
        {
            "title": "Mapa de Teoria",
            "slug": "mapa-teoria",
            "nodes": [
                {"id": "node-1", "type": "text", "text": "Inicio"},
                {"id": "node-2", "type": "file", "file": f"inbox/{note_id}.soberania.md"},
            ],
            "edges": [
                {"id": "edge-1", "from_node": "node-1", "to_node": "node-2", "label": "origina"},
            ],
        },
    )
    assert not canvas_call.is_error
    assert canvas_call.structured_content["data"]["slug"] == "mapa-teoria"

    # 13. Search notes in read model
    search_call = await server.call_tool("search_notes", {"query": "Soberania", "folder": "all"})
    assert not search_call.is_error
    assert len(search_call.structured_content["data"]) >= 1

    # 14. Inspect vault health
    health_call = await server.call_tool("inspect_vault_health", {})
    assert not health_call.is_error
    assert health_call.structured_content["data"]["total_notes"] >= 1

    # 15. Lifecycle: archive note and unarchive (strictly to inbox/)
    arch_call = await server.call_tool("archive_note", {"identifier": note_id})
    assert not arch_call.is_error
    assert arch_call.structured_content["data"]["folder"] == "archive"

    unarch_call = await server.call_tool("unarchive_note", {"identifier": note_id})
    assert not unarch_call.is_error
    assert unarch_call.structured_content["data"]["folder"] == "inbox"

    # 16. Rename note slug
    ren_call = await server.call_tool("rename_note_slug", {"identifier": note_id, "new_slug": "soberania-nacional"})
    assert not ren_call.is_error
    assert ren_call.structured_content["data"]["slug"] == "soberania-nacional"

    # 17. Read resources
    note_content = await server.read_resource(f"slipbox://notes/{note_id}")
    parsed_note_resource = json.loads(note_content[0].content)
    assert parsed_note_resource["id"] == note_id
    assert parsed_note_resource["slug"] == "soberania-nacional"

    health_content = await server.read_resource("slipbox://vault/health")
    parsed_health = json.loads(health_content[0].content)
    assert "total_notes" in parsed_health


@pytest.mark.asyncio
async def test_mcp_backmatter_only_links_invariant_e2e(tmp_path: Path) -> None:
    # Arrange
    config = SlipboxConfig(vault_root=tmp_path / "invariant_vault")
    server = create_mcp_server(config=config)

    prose_with_inline = ("Prosa tecnica detalhada sobre arquitetura de software e sistemas distribuidos. " * 4) + "Veja [[20261221153631.inteligencia-computacional]] e [guia](notas/foo.md)."
    links = {f"Conceito {i}": f"Relacao conceitual {i}." for i in range(5)}
    glossary = {f"Termo {i}": f"Definicao objetiva do termo {i}." for i in range(5)}

    # Act 1: create_note with inline links -> succeeds with advisory warnings
    create_call = await server.call_tool(
        "create_note",
        {
            "title": "Arquitetura Modular",
            "abstract": "Nota permanente de teste verificando que links inline na prosa sao bloqueados na promocao e auditados corretamente.",
            "body": prose_with_inline,
            "language": "pt",
            "tags": ["arquitetura"],
            "link_block": links,
            "glossary_block": glossary,
        },
    )
    assert not create_call.is_error
    create_res = create_call.structured_content
    assert create_res["success"] is True
    assert any("NoInlineLinksInBodyRule" in w for w in create_res["warnings"])
    note_id = create_res["data"]["id"]

    # Act 2: audit_note and audit_backmatter report violations; promote_note blocks
    audit_call = await server.call_tool("audit_note", {"identifier": note_id})
    assert audit_call.structured_content["data"]["is_satisfied"] is False
    assert any(v["rule"] == "NoInlineLinksInBodyRule" for v in audit_call.structured_content["data"]["violations"])

    back_call = await server.call_tool("audit_backmatter", {"identifier": note_id})
    assert back_call.structured_content["data"]["inline_links_in_body_count"] == 2

    promote_blocked = await server.call_tool("promote_note", {"identifier": note_id})
    assert promote_blocked.structured_content["success"] is False
    assert any(e["rule"] == "NoInlineLinksInBodyRule" for e in promote_blocked.structured_content["validation_errors"])

    # Act 3: clean prose (keeping code examples with wikilinks) -> audit passes and promote succeeds
    clean_prose = ("Prosa tecnica detalhada sobre arquitetura de software e sistemas distribuidos. " * 4) + "Sintaxe literal em codigo inline `[[Conceito]]`.\n\n" + "```markdown\n[[20261221153631.inteligencia-computacional]]\n```"
    update_call = await server.call_tool("update_body", {"identifier": note_id, "new_body": clean_prose})
    assert update_call.structured_content["success"] is True
    assert update_call.structured_content["warnings"] == []

    audit_clean = await server.call_tool("audit_note", {"identifier": note_id})
    assert audit_clean.structured_content["data"]["is_satisfied"] is True

    promote_ok = await server.call_tool("promote_note", {"identifier": note_id})
    assert promote_ok.structured_content["success"] is True
    assert promote_ok.structured_content["data"]["folder"] == "notes"
