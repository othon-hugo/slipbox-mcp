"""Unit tests for lossless round-trip AST serialization."""

from __future__ import annotations

from slipbox.domain.models import NoteBody
from slipbox.infrastructure.parser.engine import AstEngine
from slipbox.infrastructure.parser.serializer import AstSerializer

SAMPLE_ROUNDTRIP_MARKDOWN = """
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
---

# Estado: Conceito e Elementos Fundamentais

O Estado e a pessoa juridica de direito publico que exerce soberania sobre um determinado territorio e seu povo.

%% link-block
- [[20260530122128.governo]]: orgao que define diretrizes
- [[20260530123500.administracao-publica]]: gestao executiva
%%

%% glossary-block
- [[Soberania]]: poder supremo originario
- [[Orgaos Publicos]]: centros de competencia despersonalizados
%%
""".strip()


def test_roundtrip_fidelity_preserves_content() -> None:
    # Arrange
    engine = AstEngine()
    serializer = AstSerializer()

    # Act
    metadata, body = engine.parse(raw_content=SAMPLE_ROUNDTRIP_MARKDOWN)
    serialized = serializer.serialize(metadata=metadata, body=body)
    re_parsed_meta, re_parsed_body = engine.parse(raw_content=serialized)

    # Assert
    assert re_parsed_meta.id == metadata.id
    assert re_parsed_meta.title == metadata.title
    assert re_parsed_meta.abstract == metadata.abstract
    assert re_parsed_meta.date == metadata.date
    assert re_parsed_meta.language == metadata.language
    assert re_parsed_meta.tags == metadata.tags
    assert re_parsed_meta.alias == metadata.alias

    assert re_parsed_body.h1_title == body.h1_title
    assert re_parsed_body.h1_subtitle == body.h1_subtitle
    assert re_parsed_body.prose == body.prose
    assert len(re_parsed_body.link_entries) == len(body.link_entries)
    assert len(re_parsed_body.glossary_entries) == len(body.glossary_entries)


def test_surgical_body_update_preserves_blocks_and_metadata() -> None:
    # Arrange
    engine = AstEngine()
    serializer = AstSerializer()
    metadata, body = engine.parse(raw_content=SAMPLE_ROUNDTRIP_MARKDOWN)

    new_prose = "Nova prosa refinada e expandida sobre o conceito juridico e social do Estado contemporaneo."
    updated_body = NoteBody(
        raw_text=body.raw_text,
        h1_title=body.h1_title,
        h1_subtitle=body.h1_subtitle,
        prose=new_prose,
        link_entries=body.link_entries,
        glossary_entries=body.glossary_entries,
    )

    # Act
    serialized = serializer.serialize(metadata=metadata, body=updated_body)
    re_meta, re_body = engine.parse(raw_content=serialized)

    # Assert
    assert re_body.prose == new_prose
    assert re_meta.id == metadata.id
    assert len(re_body.link_entries) == 2
    assert len(re_body.glossary_entries) == 2


def test_serializer_generates_standard_backmatters() -> None:
    # Arrange
    serializer = AstSerializer()
    from slipbox.domain.enums import SupportedLanguage
    from slipbox.domain.models import GlossaryEntry, LinkEntry, NoteMetadata
    from slipbox.domain.value_objects import NoteId, TimestampDate, Wikilink

    metadata = NoteMetadata(
        id=NoteId(value="20260530121554"),
        title="Teste",
        abstract=None,
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
    )
    body = NoteBody(
        raw_text="",
        h1_title="Teste",
        h1_subtitle=None,
        prose="Prosa de teste.",
        link_entries=[LinkEntry(target=Wikilink.parse("[[20260530122128.governo]]"), description="descricao")],
        glossary_entries=[GlossaryEntry(term=Wikilink.parse("[[Soberania]]"), definition="definicao")],
    )

    # Act
    serialized = serializer.serialize(metadata=metadata, body=body)

    # Assert
    assert "%% link-block\n" in serialized
    assert "%% link-block %%\n" not in serialized
    assert "%% glossary-block\n" in serialized
    assert "%% glossary-block %%\n" not in serialized
