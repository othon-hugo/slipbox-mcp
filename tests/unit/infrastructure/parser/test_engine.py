"""Unit tests for the CommonMark AST parser engine."""

from __future__ import annotations

from slipbox.domain.enums import SupportedLanguage
from slipbox.domain.value_objects import NoteId
from slipbox.infrastructure.parser.engine import AstEngine

SAMPLE_NOTE_MARKDOWN = """
---
id: "20260530121554"
title: "Estado"
abstract: "Conceito fundamental de pessoa jurídica de direito público dotada de soberania territorial, povo e governo autônomo, estruturando as relações de poder."
date: "2026-05-30 12:15:54"
language: "pt"
tags:
  - "direito-administrativo"
  - "teoria-geral"
alias:
  - "State"
  - "Teoria do Estado"
---

# Estado: Conceito e Elementos Fundamentais

O Estado e a pessoa juridica de direito publico que exerce soberania sobre um determinado territorio e seu povo.

%% link-block %%
- [[20260530122128.governo]]: orgao que define diretrizes
- [[20260530123500.administracao-publica]]: gestao executiva
%%

%% glossary-block %%
- [[Soberania]]: poder supremo originario
- [[Orgaos Publicos]]: centros de competencia despersonalizados
%%
""".strip()


def test_ast_engine_parses_frontmatter_metadata() -> None:
    # Arrange
    engine = AstEngine()

    # Act
    metadata, _ = engine.parse(raw_content=SAMPLE_NOTE_MARKDOWN)

    # Assert
    assert metadata.id == NoteId(value="20260530121554")
    assert metadata.title == "Estado"
    assert metadata.abstract is not None
    assert "pessoa jurídica de direito público" in metadata.abstract.value
    assert metadata.language == SupportedLanguage.PT
    assert len(metadata.tags) == 2
    assert metadata.tags[0].value == "direito-administrativo"
    assert metadata.alias == ["State", "Teoria do Estado"]


def test_ast_engine_parses_headings_and_prose() -> None:
    # Arrange
    engine = AstEngine()

    # Act
    _, body = engine.parse(raw_content=SAMPLE_NOTE_MARKDOWN)

    # Assert
    assert body.h1_title == "Estado"
    assert body.h1_subtitle == "Conceito e Elementos Fundamentais"
    assert "O Estado e a pessoa juridica de direito publico" in body.prose


def test_ast_engine_parses_link_and_glossary_blocks() -> None:
    # Arrange
    engine = AstEngine()

    # Act
    _, body = engine.parse(raw_content=SAMPLE_NOTE_MARKDOWN)

    # Assert
    assert len(body.link_entries) == 2
    assert body.link_entries[0].target.target == "20260530122128.governo"
    assert body.link_entries[0].description == "orgao que define diretrizes"

    assert len(body.glossary_entries) == 2
    assert body.glossary_entries[0].term.target == "Soberania"
    assert body.glossary_entries[0].definition == "poder supremo originario"


def test_ast_engine_parses_backmatters_without_trailing_percent() -> None:
    # Arrange
    engine = AstEngine()
    content = (
        "---\n"
        'id: "20260530121554"\n'
        'title: "Nota Teste"\n'
        'date: "2026-05-30 12:15:54"\n'
        'language: "pt"\n'
        "---\n\n"
        "# Nota Teste\n\n"
        "Corpo de texto.\n\n"
        "%% link-block\n"
        "- [[20260530122128.governo]]: orgao que define diretrizes\n"
        "%%\n\n"
        "%% glossary-block\n"
        "- [[Soberania]]: poder supremo originario\n"
        "%%\n"
    )

    # Act
    _, body = engine.parse(raw_content=content)

    # Assert
    assert len(body.link_entries) == 1
    assert body.link_entries[0].target.target == "20260530122128.governo"
    assert body.link_entries[0].description == "orgao que define diretrizes"
    assert len(body.glossary_entries) == 1
    assert body.glossary_entries[0].term.target == "Soberania"
    assert body.glossary_entries[0].definition == "poder supremo originario"
