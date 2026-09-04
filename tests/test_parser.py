"""
Tests for Markdown and YAML parsing and serialization routines.
"""

from pathlib import Path

from slipbox_mcp.models import NoteFrontmatter
from slipbox_mcp.parser import (
    parse_note_content,
    parse_wikilink_targets,
    serialize_note,
)


def test_parse_note_content_with_complete_frontmatter_and_blocks_returns_populated_document() -> (
    None
):
    # Arrange
    raw_markdown = """---
id: 20260530121138
title: Aparato Estatal
date: 2026-05-30 12:11:38
language: pt
tags:
  - direito-administrativo
  - organizacao
alias:
  - Aparelhamento do Estado
---
# Aparato Estatal: Estrutura Instrumental

O aparato estatal atua sob relacao de subordinacao.

%% link-block
- [[20260530121554.estado]]
- [[20260530122128.governo]]
%%

%% glossary-block
- [[Orgao Publico]]: centro despersonalizado
%%
"""
    mock_path = Path("/tmp/inbox/20260530121138.aparato-estatal.md")

    # Act
    doc = parse_note_content(
        content=raw_markdown,
        file_path=mock_path,
        folder="inbox",
    )

    # Assert
    assert doc.id == "20260530121138"
    assert doc.frontmatter.title == "Aparato Estatal"
    assert doc.frontmatter.language == "pt"
    assert doc.frontmatter.tags == ["direito-administrativo", "organizacao"]
    assert doc.frontmatter.alias == ["Aparelhamento do Estado"]
    assert doc.h1_title == "Aparato Estatal"
    assert doc.h1_subtitle == "Estrutura Instrumental"
    assert "O aparato estatal atua sob relacao de subordinacao." in doc.body
    assert "20260530121554.estado" in doc.wikilinks
    assert "20260530122128.governo" in doc.wikilinks
    assert "Orgao Publico" in doc.wikilinks
    assert doc.link_block_raw is not None
    assert doc.glossary_block_raw is not None


def test_parse_note_content_without_subtitle_extracts_clean_title() -> None:
    # Arrange
    raw_markdown = """---
id: 20260530121554
title: Estado
date: 2026-05-30 12:15:54
language: pt
tags: []
---
# Estado

Definicao de Estado.
"""
    mock_path = Path("/tmp/notes/20260530121554.estado.md")

    # Act
    doc = parse_note_content(
        content=raw_markdown,
        file_path=mock_path,
        folder="notes",
    )

    # Assert
    assert doc.h1_title == "Estado"
    assert doc.h1_subtitle is None
    assert doc.body == "Definicao de Estado."


def test_serialize_note_with_list_blocks_formats_correct_markdown() -> None:
    # Arrange
    fm = NoteFrontmatter(
        id="20260101120000",
        title="Sistemas Distribuidos",
        date="2026-01-01 12:00:00",
        language="pt",
        tags=["computacao", "arquitetura"],
        alias=["Distributed Systems"],
    )

    # Act
    output = serialize_note(
        frontmatter=fm,
        title="Sistemas Distribuidos",
        subtitle="Conceitos Fundamentais",
        body="Colecao de computadores autonomos conectados via rede.",
        link_block=[
            "[[Concorrencia]]: sincronizacao de nos",
            "[[Tolerancia a Falhas]]",
        ],
        glossary_block=["[[CAP]]: Teorema da Consistencia"],
    )

    # Assert
    assert "id: '20260101120000'" in output or "id: 20260101120000" in output
    assert "title: Sistemas Distribuidos" in output
    assert "# Sistemas Distribuidos: Conceitos Fundamentais" in output
    assert (
        "%% link-block\n- [[Concorrencia]]: sincronizacao de nos\n- [[Tolerancia a Falhas]]\n%%"
        in output
    )
    assert "%% glossary-block\n- [[CAP]]: Teorema da Consistencia\n%%" in output


def test_parse_wikilink_targets_extracts_all_unique_links() -> None:
    # Arrange
    content = "Texto com [[Nota A]], [[Nota B|Alias]] e [[Nota A]] repetida."

    # Act
    targets = parse_wikilink_targets(content=content)

    # Assert
    assert targets == ["Nota A", "Nota B"]


def test_serialize_note_with_dict_blocks_formats_correct_markdown() -> None:
    # Arrange
    fm = NoteFrontmatter(
        id="20260101120000",
        title="Sistemas Distribuidos",
        date="2026-01-01 12:00:00",
        language="pt",
        tags=["computacao"],
        alias=[],
    )

    # Act
    output = serialize_note(
        frontmatter=fm,
        title="Sistemas Distribuidos",
        subtitle=None,
        body="Body text.",
        link_block={
            "20260101120100.concorrencia": "sincronizacao de nos",
            "Tolerancia a Falhas": "resiliencia",
        },
        glossary_block={"CAP": "Teorema de consistencia"},
    )

    # Assert
    assert (
        "%% link-block\n- [[20260101120100.concorrencia]]: sincronizacao de nos\n- [[Tolerancia a Falhas]]: resiliencia\n%%"
        in output
    )
    assert "%% glossary-block\n- [[CAP]]: Teorema de consistencia\n%%" in output
