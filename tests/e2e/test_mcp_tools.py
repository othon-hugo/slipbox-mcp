"""End-to-end integration tests for the Slipbox FastMCP server and tool catalog."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from mcp.server.mcpserver import MCPServer
from mcp.types import CallToolResult

from slipbox.infrastructure.config import SlipboxConfig
from slipbox.interfaces.mcp.server import create_mcp_server


async def _call_tool(
    server: MCPServer,
    name: str,
    arguments: dict[str, Any],
) -> CallToolResult:
    result = await server.call_tool(name, arguments)
    assert isinstance(result, CallToolResult)

    return result


async def _read_resource_text(server: MCPServer, uri: str) -> str:
    content = await server.read_resource(uri)
    assert isinstance(content, list)
    assert len(content) >= 1

    return str(content[0].content)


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
    create_call = await _call_tool(
        server,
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
    read_call = await _call_tool(server, "read_note", {"identifier": note_id})
    assert not read_call.is_error
    assert read_call.structured_content["success"] is True
    assert read_call.structured_content["data"]["title"] == "Soberania"

    # 5. Granular update: update_title
    up_title = await _call_tool(server, "update_title", {"identifier": note_id, "new_title": "Soberania Estatal"})
    assert not up_title.is_error
    assert up_title.structured_content["data"]["title"] == "Soberania Estatal"

    # 6. Granular update: update_abstract (compact mutation summary)
    new_abs = "Resumo reformulado sobre a soberania estatal e o poder constituinte originario no direito moderno publico."
    up_abs = await _call_tool(server, "update_abstract", {"identifier": note_id, "new_abstract": new_abs})
    assert not up_abs.is_error
    assert up_abs.structured_content["success"] is True
    assert "body" not in up_abs.structured_content["data"]
    assert up_abs.structured_content["data"]["changed"]["abstract"] == new_abs

    # 7. Add links and glossary terms (compact mutation summary)
    add_link = await _call_tool(
        server,
        "add_note_link",
        {
            "identifier": note_id,
            "target": "20260530121500.estado",
            "description": "relacao com estado",
        },
    )
    assert not add_link.is_error
    assert add_link.structured_content["data"]["links_count"] == 1
    assert "body" not in add_link.structured_content["data"]

    add_term = await _call_tool(
        server,
        "add_glossary_term",
        {
            "identifier": note_id,
            "term": "[[Poder Originario]]",
            "definition": "Poder que nao deriva de nenhum outro — inaugura a ordem constitucional.",
        },
    )
    assert not add_term.is_error
    assert add_term.structured_content["data"]["glossary_count"] == 1

    # 8. Structural inspection via inspect_note
    inspect_call = await _call_tool(
        server,
        "inspect_note",
        {"identifier": note_id, "fields": ["headings", "links", "glossary"]},
    )
    assert not inspect_call.is_error
    assert len(inspect_call.structured_content["data"]["links"]) == 1
    assert len(inspect_call.structured_content["data"]["glossary"]) == 1

    # 9. Audit note
    audit_call = await _call_tool(server, "audit_note", {"identifier": note_id})
    assert not audit_call.is_error
    assert "violations" in audit_call.structured_content["data"]

    # 10. Trace connections
    trace_call = await _call_tool(server, "trace_connections", {"identifier": note_id})
    assert not trace_call.is_error
    assert trace_call.structured_content["data"]["outgoing_count"] == 1

    # 11. Normalize note
    norm_call = await _call_tool(server, "normalize_note", {"identifier": note_id})
    assert not norm_call.is_error
    assert norm_call.structured_content["success"] is True

    # 12. Create Canvas
    canvas_call = await _call_tool(
        server,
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
    search_call = await _call_tool(server, "search_notes", {"query": "Soberania", "folder": "all"})
    assert not search_call.is_error
    assert len(search_call.structured_content["data"]) >= 1

    # 14. Inspect vault health
    health_call = await _call_tool(server, "inspect_vault_health", {})
    assert not health_call.is_error
    assert health_call.structured_content["data"]["total_notes"] >= 1

    # 15. Lifecycle: archive note and unarchive (strictly to inbox/)
    arch_call = await _call_tool(server, "archive_note", {"identifier": note_id})
    assert not arch_call.is_error
    assert arch_call.structured_content["data"]["folder"] == "archive"

    unarch_call = await _call_tool(server, "unarchive_note", {"identifier": note_id})
    assert not unarch_call.is_error
    assert unarch_call.structured_content["data"]["folder"] == "inbox"

    # 16. Rename note slug
    ren_call = await _call_tool(server, "rename_note_slug", {"identifier": note_id, "new_slug": "soberania-nacional"})
    assert not ren_call.is_error
    assert ren_call.structured_content["data"]["slug"] == "soberania-nacional"

    # 17. Read resources
    note_content = await _read_resource_text(server=server, uri=f"slipbox://notes/{note_id}")
    parsed_note_resource = json.loads(note_content)
    assert parsed_note_resource["id"] == note_id
    assert parsed_note_resource["slug"] == "soberania-nacional"

    health_content = await _read_resource_text(server=server, uri="slipbox://vault/health")
    parsed_health = json.loads(health_content)
    assert "total_notes" in parsed_health


@pytest.mark.asyncio
async def test_mcp_backmatter_only_links_invariant_e2e(tmp_path: Path) -> None:
    # Arrange
    config = SlipboxConfig(vault_root=tmp_path / "invariant_vault")
    server = create_mcp_server(config=config)

    prose_with_inline = ("Prosa tecnica detalhada sobre arquitetura de software e sistemas distribuidos. " * 15) + "Veja [[20261221153631.inteligencia-computacional]] e [guia](notas/foo.md)."
    links = {f"Conceito {i}": f"Relacao conceitual estruturada {i}." for i in range(5)}
    glossary = {f"Termo {i}": f"Definicao objetiva do termo {i} — analogia mnemonica." for i in range(5)}

    # Act 1: create_note with inline links -> succeeds with advisory warnings
    create_call = await _call_tool(
        server,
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
    audit_call = await _call_tool(server, "audit_note", {"identifier": note_id})
    assert audit_call.structured_content["data"]["is_satisfied"] is False
    assert any(v["rule"] == "NoInlineLinksInBodyRule" for v in audit_call.structured_content["data"]["violations"])

    back_call = await _call_tool(server, "audit_backmatter", {"identifier": note_id})
    assert back_call.structured_content["data"]["inline_links_in_body_count"] == 2

    promote_blocked = await _call_tool(server, "promote_note", {"identifier": note_id})
    assert promote_blocked.structured_content["success"] is False
    assert any(e["rule"] == "NoInlineLinksInBodyRule" for e in promote_blocked.structured_content["validation_errors"])

    # Act 3: clean prose (keeping code examples with wikilinks) -> audit passes and promote succeeds
    clean_prose = ("Prosa tecnica detalhada sobre arquitetura de software e sistemas distribuidos. " * 15) + "Sintaxe literal em codigo inline `[[Conceito]]`.\n\n" + "```markdown\n[[20261221153631.inteligencia-computacional]]\n```"
    update_call = await _call_tool(server, "update_body", {"identifier": note_id, "new_body": clean_prose})
    assert update_call.structured_content["success"] is True
    assert "warnings" not in update_call.structured_content

    audit_clean = await _call_tool(server, "audit_note", {"identifier": note_id})
    assert audit_clean.structured_content["data"]["is_satisfied"] is True

    promote_ok = await _call_tool(server, "promote_note", {"identifier": note_id})
    assert promote_ok.structured_content["success"] is True
    assert promote_ok.structured_content["data"]["folder"] == "notes"


@pytest.mark.asyncio
async def test_mcp_batch_tools_and_token_optimizations_e2e(tmp_path: Path) -> None:
    # Arrange
    config = SlipboxConfig(vault_root=tmp_path / "batch_vault")
    server = create_mcp_server(config=config)
    long_prose = "## Definicao\n\n" + ("Conteudo tecnico aprofundado sobre sistemas de regras e inferencia logica. " * 16) + "\n\n## Mecanismo\n\nExplicacao inicial do mecanismo."

    create_res = (
        await _call_tool(
            server,
            "create_note",
            {
                "title": "Encadeamento",
                "abstract": "Nota de teste para validar ferramentas em lote, respostas compactas, busca sem abstract e substituicao cirurgica de secoes.",
                "body": long_prose,
                "language": "pt",
                "tags": ["logica"],
            },
        )
    ).structured_content
    assert create_res["success"] is True
    assert "body" not in create_res["data"]
    note_id = create_res["data"]["id"]

    # Act 1: Batch add links & glossary terms
    links_res = (
        await _call_tool(
            server,
            "add_note_links",
            {
                "identifier": note_id,
                "links": {f"Conceito {i}": f"Relacao conceitual {i}." for i in range(5)},
            },
        )
    ).structured_content
    assert links_res["data"]["links_count"] == 5

    terms_res = (
        await _call_tool(
            server,
            "add_glossary_terms",
            {
                "identifier": note_id,
                "terms": {f"Termo {i}": f"Definicao {i} — analogia {i}." for i in range(5)},
            },
        )
    ).structured_content
    assert terms_res["data"]["glossary_count"] == 5

    # Act 2: replace_section and inspect_note(section_heading)
    rep_res = (
        await _call_tool(
            server,
            "replace_section",
            {"identifier": note_id, "heading": "Mecanismo", "new_content": "Explicacao revisada do mecanismo interno."},
        )
    ).structured_content
    assert rep_res["success"] is True

    sec_res = (await _call_tool(server, "inspect_note", {"identifier": note_id, "section_heading": "Mecanismo"})).structured_content
    assert "Explicacao revisada do mecanismo interno." in sec_res["data"]["section"]

    # Act 3: search_notes compact by default
    search_res = (await _call_tool(server, "search_notes", {"query": "Encadeamento"})).structured_content
    assert "abstract" not in search_res["data"][0]

    # Act 4: audit_notes & promote_notes batch
    batch_audit = (await _call_tool(server, "audit_notes", {"folder": "inbox", "min_chars": 8000})).structured_content
    assert batch_audit["data"]["total"] == 1
    assert batch_audit["data"]["passed_count"] == 1
    assert batch_audit["data"]["notes"][0]["below_depth_floor"] is True

    batch_promote = (await _call_tool(server, "promote_notes", {"from_inbox": True})).structured_content
    assert batch_promote["data"]["promoted_count"] == 1
    assert batch_promote["data"]["blocked_count"] == 0
