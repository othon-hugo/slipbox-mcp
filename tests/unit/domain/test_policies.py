"""Unit tests for domain note validation policies and rules."""

from __future__ import annotations

from slipbox.domain.enums import SupportedLanguage, VaultFolder
from slipbox.domain.models import (
    GlossaryEntry,
    LinkEntry,
    Note,
    NoteBody,
    NoteMetadata,
)
from slipbox.domain.policies import (
    BodyLengthRule,
    FleetingNotePolicy,
    GlossaryBlockRule,
    IdDateConsistencyRule,
    LinkBlockAnchorsRule,
    NoInlineLinksInBodyRule,
    PermanentNotePolicy,
    PolicyContext,
    ViolationSeverity,
)
from slipbox.domain.value_objects import (
    NoteAbstract,
    NoteId,
    Slug,
    Tag,
    TimestampDate,
    Wikilink,
)


def create_valid_permanent_note(existing_slugs: set[str] | None = None) -> tuple[Note, PolicyContext]:
    """Helper creating a 100% compliant permanent note."""
    metadata = NoteMetadata(
        id=NoteId(value="20260530121554"),
        title="Estado",
        abstract=NoteAbstract(value=("Conceito fundamental de pessoa jurídica de direito público dotada de soberania territorial, povo e governo autônomo, estruturando as relações de poder.")),
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[Tag(value="direito-administrativo"), Tag(value="teoria-geral")],
        alias=["State"],
    )

    valid_targets = [
        "20260530122128.governo",
        "20260530123500.administracao-publica",
        "20260530124000.servico-publico",
        "20260530124500.interesse-coletivo",
        "20260530125000.soberania",
    ]

    link_entries = [LinkEntry(target=Wikilink.parse(raw=f"[[{target}]]"), description=f"Descricao {i}") for i, target in enumerate(valid_targets)]

    glossary_terms = ["Soberania", "Governo", "Povo", "Territorio", "Finalidade"]
    glossary_entries = [GlossaryEntry(term=Wikilink.parse(raw=f"[[{term}]]"), definition=f"Definicao conceitual de {term}.") for term in glossary_terms]

    body = NoteBody(
        raw_text="# Estado: Conceito e Elementos\n\n" + ("Prosa substancial explicativa sobre o Estado. " * 8),
        h1_title="Estado",
        h1_subtitle="Conceito e Elementos",
        prose="Prosa substancial explicativa sobre o Estado. " * 8,
        link_entries=link_entries,
        glossary_entries=glossary_entries,
    )

    note = Note(
        metadata=metadata,
        body=body,
        slug=Slug(value="estado"),
        folder=VaultFolder.NOTES,
    )

    all_existing = existing_slugs or set(valid_targets)
    context = PolicyContext(
        target_folder=VaultFolder.NOTES,
        file_exists_lookup=lambda target: target in all_existing,
    )

    return note, context


def test_permanent_note_policy_satisfied_for_compliant_note() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    policy = PermanentNotePolicy()

    # Act
    result = policy.evaluate(note=note, context=context)

    # Assert
    assert result.is_satisfied is True
    assert len(result.violations) == 0


def test_link_block_anchors_rule_rejects_fewer_than_five_links() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    truncated_body = NoteBody(
        raw_text=note.body.raw_text,
        h1_title=note.body.h1_title,
        h1_subtitle=note.body.h1_subtitle,
        prose=note.body.prose,
        link_entries=note.body.link_entries[:4],  # Only 4 links
        glossary_entries=note.body.glossary_entries,
    )
    insufficient_note = Note(
        metadata=note.metadata,
        body=truncated_body,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    rule = LinkBlockAnchorsRule(min_links=5)
    violations = rule.evaluate(note=insufficient_note, context=context)

    # Assert
    assert len(violations) == 1
    assert violations[0].rule_name == "LinkBlockAnchorsRule"
    assert violations[0].severity == ViolationSeverity.ERROR
    assert "no minimo 5 conexoes" in violations[0].message


def test_link_block_anchors_rule_rejects_broken_file_references() -> None:
    # Arrange
    note, _ = create_valid_permanent_note()
    # Context where one target is missing from the vault
    broken_context = PolicyContext(
        target_folder=VaultFolder.NOTES,
        file_exists_lookup=lambda target: target != "20260530125000.soberania",
    )

    # Act
    rule = LinkBlockAnchorsRule(min_links=5)
    violations = rule.evaluate(note=note, context=broken_context)

    # Assert
    assert len(violations) == 1
    assert violations[0].rule_name == "LinkBlockAnchorsRule"
    assert "arquivo inexistente" in violations[0].message
    assert "20260530125000.soberania" in violations[0].message


def test_glossary_block_rule_rejects_fewer_than_five_terms() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    truncated_body = NoteBody(
        raw_text=note.body.raw_text,
        h1_title=note.body.h1_title,
        h1_subtitle=note.body.h1_subtitle,
        prose=note.body.prose,
        link_entries=note.body.link_entries,
        glossary_entries=note.body.glossary_entries[:3],  # Only 3 terms
    )
    insufficient_note = Note(
        metadata=note.metadata,
        body=truncated_body,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    rule = GlossaryBlockRule(min_items=5)
    violations = rule.evaluate(note=insufficient_note, context=context)

    # Assert
    assert len(violations) == 1
    assert violations[0].rule_name == "GlossaryBlockRule"
    assert "no minimo 5 termos" in violations[0].message


def test_body_length_rule_rejects_body_too_short() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    short_body = NoteBody(
        raw_text="# Estado\n\nCurto.",
        h1_title="Estado",
        h1_subtitle=None,
        prose="Curto.",
        link_entries=note.body.link_entries,
        glossary_entries=note.body.glossary_entries,
    )
    short_note = Note(
        metadata=note.metadata,
        body=short_body,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    rule = BodyLengthRule(min_chars=200)
    violations = rule.evaluate(note=short_note, context=context)

    # Assert
    assert len(violations) == 1
    assert violations[0].rule_name == "BodyLengthRule"
    assert "no minimo 200 caracteres" in violations[0].message


def test_id_date_consistency_rule_detects_mismatch() -> None:
    # Arrange
    divergent_metadata = NoteMetadata(
        id=NoteId(value="20260530121554"),
        title="Estado",
        abstract=NoteAbstract(value="A" * 120),
        date=TimestampDate(value="2026-05-30 12:15:99"),  # Mismatch with 54
        language=SupportedLanguage.PT,
        tags=[],
        alias=[],
    )
    note, context = create_valid_permanent_note()
    divergent_note = Note(
        metadata=divergent_metadata,
        body=note.body,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    rule = IdDateConsistencyRule()
    violations = rule.evaluate(note=divergent_note, context=context)

    # Assert
    assert len(violations) == 1
    assert violations[0].rule_name == "IdDateConsistencyRule"
    assert "nao correspondem" in violations[0].message


def test_fleeting_note_policy_emits_warnings_without_blocking() -> None:
    # Arrange: draft note with 0 links, 0 glossary terms, short prose
    metadata = NoteMetadata(
        id=NoteId(value="20260530121554"),
        title="Rascunho Inicial",
        abstract=None,
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[Tag(value="ideias")],
        alias=[],
    )
    body = NoteBody(
        raw_text="# Rascunho Inicial\n\nApenas uma frase rapida.",
        h1_title="Rascunho Inicial",
        h1_subtitle=None,
        prose="Apenas uma frase rapida.",
        link_entries=[],
        glossary_entries=[],
    )
    draft_note = Note(
        metadata=metadata,
        body=body,
        slug=Slug(value="rascunho-inicial"),
        folder=VaultFolder.INBOX,
    )
    context = PolicyContext(target_folder=VaultFolder.INBOX)
    policy = FleetingNotePolicy()

    # Act
    result = policy.evaluate(note=draft_note, context=context)

    # Assert
    assert result.is_satisfied is True  # Inbox draft is allowed!
    assert len(result.violations) == 0  # Zero blocking errors
    assert len(result.warnings) >= 3  # Warnings emitted for abstract, links, glossary, body length
    assert all(w.severity == ViolationSeverity.WARNING for w in result.warnings)


def test_no_inline_links_rule_passes_when_prose_is_clean() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    rule = NoInlineLinksInBodyRule()

    # Act
    violations = rule.evaluate(note=note, context=context)

    # Assert
    assert violations == []


def test_no_inline_links_rule_rejects_file_and_concept_wikilinks_in_prose() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    prose = "Primeiro paragrafo sem links.\nVeja [[20261221153631.inteligencia-computacional]] para aprofundamento.\nTambem se relaciona com [[Conceito]] na mesma nota."
    body_with_wikilinks = NoteBody(
        raw_text=f"# Estado\n\n{prose}",
        h1_title=note.body.h1_title,
        h1_subtitle=note.body.h1_subtitle,
        prose=prose,
        link_entries=note.body.link_entries,
        glossary_entries=note.body.glossary_entries,
    )
    invalid_note = Note(
        metadata=note.metadata,
        body=body_with_wikilinks,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    rule = NoInlineLinksInBodyRule()

    # Act
    violations = rule.evaluate(note=invalid_note, context=context)

    # Assert
    assert len(violations) == 2
    assert all(v.rule_name == "NoInlineLinksInBodyRule" for v in violations)
    assert all(v.severity == ViolationSeverity.ERROR for v in violations)
    assert all(v.field == "body" for v in violations)
    assert violations[0].rejected_value == "[[20261221153631.inteligencia-computacional]]"
    assert "linha 2" in violations[0].message
    assert "add_note_link" in violations[0].suggested_action
    assert violations[1].rejected_value == "[[Conceito]]"
    assert "linha 3" in violations[1].message


def test_no_inline_links_rule_rejects_internal_and_external_markdown_links() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    prose = "Consulte [outra nota](notas/foo.md) no repositorio.\nReferencia externa em [especificacao oficial](https://example.com/spec)."
    body_with_md_links = NoteBody(
        raw_text=f"# Estado\n\n{prose}",
        h1_title=note.body.h1_title,
        h1_subtitle=note.body.h1_subtitle,
        prose=prose,
        link_entries=note.body.link_entries,
        glossary_entries=note.body.glossary_entries,
    )
    invalid_note = Note(
        metadata=note.metadata,
        body=body_with_md_links,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    rule = NoInlineLinksInBodyRule()

    # Act
    violations = rule.evaluate(note=invalid_note, context=context)

    # Assert
    assert len(violations) == 2
    assert violations[0].rejected_value == "[outra nota](notas/foo.md)"
    assert "linha 1" in violations[0].message
    assert violations[1].rejected_value == "[especificacao oficial](https://example.com/spec)"
    assert "linha 2" in violations[1].message


def test_no_inline_links_rule_ignores_fenced_code_inline_code_and_images() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    prose = (
        "Use `[[20261221153631.exemplo]]` e `[texto](notas/foo.md)` apenas como sintaxe literal.\n\n"
        "```markdown\n"
        "- [[20261221153631.inteligencia-computacional]]: Exemplo dentro de bloco cercado\n"
        "- [link externo](https://example.com)\n"
        "```\n\n"
        "![Diagrama de arquitetura](assets/diagram.png)\n"
    )
    body_with_code = NoteBody(
        raw_text=f"# Estado\n\n{prose}",
        h1_title=note.body.h1_title,
        h1_subtitle=note.body.h1_subtitle,
        prose=prose,
        link_entries=note.body.link_entries,
        glossary_entries=note.body.glossary_entries,
    )
    clean_note = Note(
        metadata=note.metadata,
        body=body_with_code,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    rule = NoInlineLinksInBodyRule()

    # Act
    violations = rule.evaluate(note=clean_note, context=context)

    # Assert
    assert violations == []


def test_permanent_note_policy_blocks_inline_links_in_prose() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    prose = ("Prosa substancial explicativa sobre o Estado. " * 6) + "Relaciona-se a [[Soberania]]."
    invalid_note = Note(
        metadata=note.metadata,
        body=NoteBody(
            raw_text=f"# Estado\n\n{prose}",
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=prose,
            link_entries=note.body.link_entries,
            glossary_entries=note.body.glossary_entries,
        ),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    policy = PermanentNotePolicy()

    # Act
    result = policy.evaluate(note=invalid_note, context=context)

    # Assert
    assert result.is_satisfied is False
    assert any(v.rule_name == "NoInlineLinksInBodyRule" for v in result.violations)


def test_fleeting_note_policy_warns_on_inline_links_without_blocking() -> None:
    # Arrange
    note, _ = create_valid_permanent_note()
    prose = "Rascunho rapido mencionando [[Conceito]] e [referencia](https://example.com)."
    draft_note = Note(
        metadata=note.metadata,
        body=NoteBody(
            raw_text=f"# Estado\n\n{prose}",
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=prose,
            link_entries=[],
            glossary_entries=[],
        ),
        slug=note.slug,
        folder=VaultFolder.INBOX,
    )
    policy = FleetingNotePolicy()
    context = PolicyContext(target_folder=VaultFolder.INBOX)

    # Act
    result = policy.evaluate(note=draft_note, context=context)

    # Assert
    assert result.is_satisfied is True
    assert len(result.violations) == 0
    inline_warnings = [w for w in result.warnings if w.rule_name == "NoInlineLinksInBodyRule"]
    assert len(inline_warnings) == 2
    assert all(w.severity == ViolationSeverity.WARNING for w in inline_warnings)


def test_no_inline_links_rule_passes_when_prose_is_clean() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    rule = NoInlineLinksInBodyRule()

    # Act
    violations = rule.evaluate(note=note, context=context)

    # Assert
    assert violations == []


def test_no_inline_links_rule_rejects_file_and_concept_wikilinks_in_prose() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    prose = (
        "Primeiro paragrafo sem links.\n"
        "Veja [[20261221153631.inteligencia-computacional]] para aprofundamento.\n"
        "Tambem se relaciona com [[Conceito]] na mesma nota."
    )
    body_with_wikilinks = NoteBody(
        raw_text=f"# Estado\n\n{prose}",
        h1_title=note.body.h1_title,
        h1_subtitle=note.body.h1_subtitle,
        prose=prose,
        link_entries=note.body.link_entries,
        glossary_entries=note.body.glossary_entries,
    )
    invalid_note = Note(
        metadata=note.metadata,
        body=body_with_wikilinks,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    rule = NoInlineLinksInBodyRule()

    # Act
    violations = rule.evaluate(note=invalid_note, context=context)

    # Assert
    assert len(violations) == 2
    assert all(v.rule_name == "NoInlineLinksInBodyRule" for v in violations)
    assert all(v.severity == ViolationSeverity.ERROR for v in violations)
    assert all(v.field == "body" for v in violations)
    assert violations[0].rejected_value == "[[20261221153631.inteligencia-computacional]]"
    assert "linha 2" in violations[0].message
    assert "add_note_link" in violations[0].suggested_action
    assert violations[1].rejected_value == "[[Conceito]]"
    assert "linha 3" in violations[1].message


def test_no_inline_links_rule_rejects_internal_and_external_markdown_links() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    prose = (
        "Consulte [outra nota](notas/foo.md) no repositorio.\n"
        "Referencia externa em [especificacao oficial](https://example.com/spec)."
    )
    body_with_md_links = NoteBody(
        raw_text=f"# Estado\n\n{prose}",
        h1_title=note.body.h1_title,
        h1_subtitle=note.body.h1_subtitle,
        prose=prose,
        link_entries=note.body.link_entries,
        glossary_entries=note.body.glossary_entries,
    )
    invalid_note = Note(
        metadata=note.metadata,
        body=body_with_md_links,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    rule = NoInlineLinksInBodyRule()

    # Act
    violations = rule.evaluate(note=invalid_note, context=context)

    # Assert
    assert len(violations) == 2
    assert violations[0].rejected_value == "[outra nota](notas/foo.md)"
    assert "linha 1" in violations[0].message
    assert violations[1].rejected_value == "[especificacao oficial](https://example.com/spec)"
    assert "linha 2" in violations[1].message


def test_no_inline_links_rule_ignores_fenced_code_inline_code_and_images() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    prose = (
        "Use `[[20261221153631.exemplo]]` e `[texto](notas/foo.md)` apenas como sintaxe literal.\n\n"
        "```markdown\n"
        "- [[20261221153631.inteligencia-computacional]]: Exemplo dentro de bloco cercado\n"
        "- [link externo](https://example.com)\n"
        "```\n\n"
        "![Diagrama de arquitetura](assets/diagram.png)\n"
    )
    body_with_code = NoteBody(
        raw_text=f"# Estado\n\n{prose}",
        h1_title=note.body.h1_title,
        h1_subtitle=note.body.h1_subtitle,
        prose=prose,
        link_entries=note.body.link_entries,
        glossary_entries=note.body.glossary_entries,
    )
    clean_note = Note(
        metadata=note.metadata,
        body=body_with_code,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    rule = NoInlineLinksInBodyRule()

    # Act
    violations = rule.evaluate(note=clean_note, context=context)

    # Assert
    assert violations == []


def test_permanent_note_policy_blocks_inline_links_in_prose() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    prose = ("Prosa substancial explicativa sobre o Estado. " * 6) + "Relaciona-se a [[Soberania]]."
    invalid_note = Note(
        metadata=note.metadata,
        body=NoteBody(
            raw_text=f"# Estado\n\n{prose}",
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=prose,
            link_entries=note.body.link_entries,
            glossary_entries=note.body.glossary_entries,
        ),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    policy = PermanentNotePolicy()

    # Act
    result = policy.evaluate(note=invalid_note, context=context)

    # Assert
    assert result.is_satisfied is False
    assert any(v.rule_name == "NoInlineLinksInBodyRule" for v in result.violations)


def test_fleeting_note_policy_warns_on_inline_links_without_blocking() -> None:
    # Arrange
    note, _ = create_valid_permanent_note()
    prose = "Rascunho rapido mencionando [[Conceito]] e [referencia](https://example.com)."
    draft_note = Note(
        metadata=note.metadata,
        body=NoteBody(
            raw_text=f"# Estado\n\n{prose}",
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=prose,
            link_entries=[],
            glossary_entries=[],
        ),
        slug=note.slug,
        folder=VaultFolder.INBOX,
    )
    policy = FleetingNotePolicy()
    context = PolicyContext(target_folder=VaultFolder.INBOX)

    # Act
    result = policy.evaluate(note=draft_note, context=context)

    # Assert
    assert result.is_satisfied is True
    assert len(result.violations) == 0
    inline_warnings = [w for w in result.warnings if w.rule_name == "NoInlineLinksInBodyRule"]
    assert len(inline_warnings) == 2
    assert all(w.severity == ViolationSeverity.WARNING for w in inline_warnings)
