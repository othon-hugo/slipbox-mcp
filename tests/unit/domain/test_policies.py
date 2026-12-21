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
    CalloutConstraintsRule,
    ColumnZeroDelimitersRule,
    FleetingNotePolicy,
    GlossaryBlockRule,
    IdDateConsistencyRule,
    LinkBlockAnchorsRule,
    MermaidQuotedLabelsRule,
    NoEmojisRule,
    NoInlineLinksInBodyRule,
    PermanentNotePolicy,
    PolicyContext,
    TitleConsistencyRule,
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
    glossary_entries = [GlossaryEntry(term=Wikilink.parse(raw=f"[[{term}]]"), definition=f"Definicao conceitual de {term} — analogia mnemonica para {term}.") for term in glossary_terms]

    prose = "Prosa substancial explicativa sobre o Estado e seus elementos estruturais. " * 15
    body = NoteBody(
        raw_text=f"# Estado: Conceito e Elementos\n\n{prose}",
        h1_title="Estado",
        h1_subtitle="Conceito e Elementos",
        prose=prose,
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


def test_body_length_rule_enforces_1000_error_and_8000_warning_floor() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    rule = BodyLengthRule()

    # Act 1: 500 chars -> ERROR
    short_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text="# Estado\n\n" + ("a" * 500), h1_title="Estado", h1_subtitle=None, prose="a" * 500),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    short_res = rule.evaluate(note=short_note, context=context)
    assert len(short_res) == 1
    assert short_res[0].severity == ViolationSeverity.ERROR

    # Act 2: 2000 chars -> WARNING (below 8000 depth floor)
    mid_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text="# Estado\n\n" + ("a" * 2000), h1_title="Estado", h1_subtitle=None, prose="a" * 2000),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    mid_res = rule.evaluate(note=mid_note, context=context)
    assert len(mid_res) == 1
    assert mid_res[0].severity == ViolationSeverity.WARNING
    assert "8000" in mid_res[0].message

    # Act 3: 8500 chars -> zero violations
    deep_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text="# Estado\n\n" + ("a" * 8500), h1_title="Estado", h1_subtitle=None, prose="a" * 8500),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    assert rule.evaluate(note=deep_note, context=context) == []


def test_no_emojis_rule_detects_emojis_in_prose_and_title() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    emoji_note = Note(
        metadata=NoteMetadata(
            id=note.metadata.id,
            title="Estado \U0001f680",
            abstract=note.metadata.abstract,
            date=note.metadata.date,
            language=note.metadata.language,
            tags=note.metadata.tags,
            alias=note.metadata.alias,
        ),
        body=NoteBody(
            raw_text="# Estado\n\nProsa com emoji \u2705.",
            h1_title="Estado",
            h1_subtitle=None,
            prose="Prosa com emoji \u2705.",
            link_entries=note.body.link_entries,
            glossary_entries=note.body.glossary_entries,
        ),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = NoEmojisRule().evaluate(note=emoji_note, context=context)

    # Assert
    assert len(violations) == 2
    assert {v.field for v in violations} == {"title", "body"}


def test_title_consistency_rule_rejects_subtitle_in_frontmatter_and_h1_mismatch() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    bad_note = Note(
        metadata=NoteMetadata(
            id=note.metadata.id,
            title="Estado: Conceito Geral",
            abstract=note.metadata.abstract,
            date=note.metadata.date,
            language=note.metadata.language,
            tags=note.metadata.tags,
            alias=note.metadata.alias,
        ),
        body=note.body,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = TitleConsistencyRule().evaluate(note=bad_note, context=context)

    # Assert
    assert len(violations) == 2
    assert {v.field for v in violations} == {"title", "h1_title"}


def test_column_zero_delimiters_rule_rejects_indented_delimiters_outside_code() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    raw = "# Estado\n\n```markdown\n  %% link-block\n  %%\n```\n\n  %% link-block\n- [[A]]: Descricao.\n  %%\n"
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=raw, h1_title="Estado", h1_subtitle=None, prose="Prosa."),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = ColumnZeroDelimitersRule().evaluate(note=bad_note, context=context)

    # Assert
    assert len(violations) == 2
    assert all(v.rule_name == "ColumnZeroDelimitersRule" for v in violations)


def test_mermaid_quoted_labels_rule_enforces_double_quotes() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    valid_mermaid = '```mermaid\nflowchart TD\n    A["Inicio"] -->|"Sim"| B{"Valido?"}\n```'
    invalid_mermaid = "```mermaid\nflowchart TD\n    A[Inicio] -->|Sim| B{Valido?}\n```"

    valid_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=f"# Estado\n\n{valid_mermaid}", h1_title="Estado", h1_subtitle=None, prose=valid_mermaid),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    invalid_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=f"# Estado\n\n{invalid_mermaid}", h1_title="Estado", h1_subtitle=None, prose=invalid_mermaid),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    rule = MermaidQuotedLabelsRule()

    # Act & Assert
    assert rule.evaluate(note=valid_note, context=context) == []
    violations = rule.evaluate(note=invalid_note, context=context)
    assert len(violations) == 3
    assert all(v.severity == ViolationSeverity.ERROR for v in violations)


def test_callout_constraints_rule_enforces_limit_and_allowed_types() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    prose = "> [!NOTE]\n> ok\n\n> [!INFO]\n> ok\n\n> [!WARNING]\n> ok\n\n> [!TIP]\n> ok\n\n> [!DANGER]\n> bad\n"
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=f"# Estado\n\n{prose}", h1_title="Estado", h1_subtitle=None, prose=prose),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = CalloutConstraintsRule(max_callouts=4).evaluate(note=bad_note, context=context)

    # Assert
    assert len(violations) == 2
    assert any("DANGER" in v.message for v in violations)
    assert any("limite maximo de 4" in v.message for v in violations)


def test_link_block_anchors_rule_rejects_vague_duplicate_and_self_links() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    bad_links = [
        LinkEntry(target=Wikilink.parse(raw="[[20260530121554.estado]]"), description="Auto referencia invalida"),
        LinkEntry(target=Wikilink.parse(raw="[[20260530122128.governo]]"), description="see also"),
        LinkEntry(target=Wikilink.parse(raw="[[20260530122128.governo]]"), description="Entrada duplicada"),
        LinkEntry(target=Wikilink.parse(raw="[[20260530124000.servico-publico]]"), description="Atividade estatal."),
        LinkEntry(target=Wikilink.parse(raw="[[20260530124500.interesse-coletivo]]"), description="Finalidade publica."),
    ]
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=bad_links,
            glossary_entries=note.body.glossary_entries,
        ),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = LinkBlockAnchorsRule(min_links=5).evaluate(note=bad_note, context=PolicyContext(target_folder=VaultFolder.NOTES))

    # Assert
    assert any("Auto-link" in v.message for v in violations)
    assert any("vaga" in v.message for v in violations)
    assert any("duplicado" in v.message for v in violations)


def test_glossary_block_rule_rejects_duplicates_and_warns_missing_cognitive_peg() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    entries = [
        GlossaryEntry(term=Wikilink.parse(raw="[[Soberania]]"), definition="Poder supremo sem separador mnemonico."),
        GlossaryEntry(term=Wikilink.parse(raw="[[soberania]]"), definition="Duplicado — analogia."),
        GlossaryEntry(term=Wikilink.parse(raw="[[Governo]]"), definition="Definicao — analogia."),
        GlossaryEntry(term=Wikilink.parse(raw="[[Povo]]"), definition="Definicao — analogia."),
        GlossaryEntry(term=Wikilink.parse(raw="[[Territorio]]"), definition="Definicao — analogia."),
    ]
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=note.body.link_entries,
            glossary_entries=entries,
        ),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = GlossaryBlockRule(min_items=5).evaluate(note=bad_note, context=context)

    # Assert
    errors = [v for v in violations if v.severity == ViolationSeverity.ERROR]
    warnings = [v for v in violations if v.severity == ViolationSeverity.WARNING]
    assert len(errors) == 1
    assert "duplicado" in errors[0].message
    assert len(warnings) == 1
    assert "separador mnemonico" in warnings[0].message


def test_body_length_rule_enforces_1000_error_and_8000_warning_floor() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    rule = BodyLengthRule()

    # Act 1: 500 chars -> ERROR
    short_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text="# Estado\n\n" + ("a" * 500), h1_title="Estado", h1_subtitle=None, prose="a" * 500),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    short_res = rule.evaluate(note=short_note, context=context)
    assert len(short_res) == 1
    assert short_res[0].severity == ViolationSeverity.ERROR

    # Act 2: 2000 chars -> WARNING (below 8000 depth floor)
    mid_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text="# Estado\n\n" + ("a" * 2000), h1_title="Estado", h1_subtitle=None, prose="a" * 2000),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    mid_res = rule.evaluate(note=mid_note, context=context)
    assert len(mid_res) == 1
    assert mid_res[0].severity == ViolationSeverity.WARNING
    assert "8000" in mid_res[0].message

    # Act 3: 8500 chars -> zero violations
    deep_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text="# Estado\n\n" + ("a" * 8500), h1_title="Estado", h1_subtitle=None, prose="a" * 8500),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    assert rule.evaluate(note=deep_note, context=context) == []


def test_no_emojis_rule_detects_emojis_in_prose_and_title() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    emoji_note = Note(
        metadata=NoteMetadata(
            id=note.metadata.id,
            title="Estado \U0001f680",
            abstract=note.metadata.abstract,
            date=note.metadata.date,
            language=note.metadata.language,
            tags=note.metadata.tags,
            alias=note.metadata.alias,
        ),
        body=NoteBody(
            raw_text="# Estado\n\nProsa com emoji \u2705.",
            h1_title="Estado",
            h1_subtitle=None,
            prose="Prosa com emoji \u2705.",
            link_entries=note.body.link_entries,
            glossary_entries=note.body.glossary_entries,
        ),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = NoEmojisRule().evaluate(note=emoji_note, context=context)

    # Assert
    assert len(violations) == 2
    assert {v.field for v in violations} == {"title", "body"}


def test_title_consistency_rule_rejects_subtitle_in_frontmatter_and_h1_mismatch() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    bad_note = Note(
        metadata=NoteMetadata(
            id=note.metadata.id,
            title="Estado: Conceito Geral",
            abstract=note.metadata.abstract,
            date=note.metadata.date,
            language=note.metadata.language,
            tags=note.metadata.tags,
            alias=note.metadata.alias,
        ),
        body=note.body,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = TitleConsistencyRule().evaluate(note=bad_note, context=context)

    # Assert
    assert len(violations) == 2
    assert {v.field for v in violations} == {"title", "h1_title"}


def test_column_zero_delimiters_rule_rejects_indented_delimiters_outside_code() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    raw = "# Estado\n\n```markdown\n  %% link-block\n  %%\n```\n\n  %% link-block\n- [[A]]: Descricao.\n  %%\n"
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=raw, h1_title="Estado", h1_subtitle=None, prose="Prosa."),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = ColumnZeroDelimitersRule().evaluate(note=bad_note, context=context)

    # Assert
    assert len(violations) == 2
    assert all(v.rule_name == "ColumnZeroDelimitersRule" for v in violations)


def test_mermaid_quoted_labels_rule_enforces_double_quotes() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    valid_mermaid = '```mermaid\nflowchart TD\n    A["Inicio"] -->|"Sim"| B{"Valido?"}\n```'
    invalid_mermaid = "```mermaid\nflowchart TD\n    A[Inicio] -->|Sim| B{Valido?}\n```"

    valid_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=f"# Estado\n\n{valid_mermaid}", h1_title="Estado", h1_subtitle=None, prose=valid_mermaid),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    invalid_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=f"# Estado\n\n{invalid_mermaid}", h1_title="Estado", h1_subtitle=None, prose=invalid_mermaid),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    rule = MermaidQuotedLabelsRule()

    # Act & Assert
    assert rule.evaluate(note=valid_note, context=context) == []
    violations = rule.evaluate(note=invalid_note, context=context)
    assert len(violations) == 3
    assert all(v.severity == ViolationSeverity.ERROR for v in violations)


def test_callout_constraints_rule_enforces_limit_and_allowed_types() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    prose = "> [!NOTE]\n> ok\n\n> [!INFO]\n> ok\n\n> [!WARNING]\n> ok\n\n> [!TIP]\n> ok\n\n> [!DANGER]\n> bad\n"
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=f"# Estado\n\n{prose}", h1_title="Estado", h1_subtitle=None, prose=prose),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = CalloutConstraintsRule(max_callouts=4).evaluate(note=bad_note, context=context)

    # Assert
    assert len(violations) == 2
    assert any("DANGER" in v.message for v in violations)
    assert any("limite maximo de 4" in v.message for v in violations)


def test_link_block_anchors_rule_rejects_vague_duplicate_and_self_links() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    bad_links = [
        LinkEntry(target=Wikilink.parse(raw="[[20260530121554.estado]]"), description="Auto referencia invalida"),
        LinkEntry(target=Wikilink.parse(raw="[[20260530122128.governo]]"), description="see also"),
        LinkEntry(target=Wikilink.parse(raw="[[20260530122128.governo]]"), description="Entrada duplicada"),
        LinkEntry(target=Wikilink.parse(raw="[[20260530124000.servico-publico]]"), description="Atividade estatal."),
        LinkEntry(target=Wikilink.parse(raw="[[20260530124500.interesse-coletivo]]"), description="Finalidade publica."),
    ]
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=bad_links,
            glossary_entries=note.body.glossary_entries,
        ),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = LinkBlockAnchorsRule(min_links=5).evaluate(note=bad_note, context=PolicyContext(target_folder=VaultFolder.NOTES))

    # Assert
    assert any("Auto-link" in v.message for v in violations)
    assert any("vaga" in v.message for v in violations)
    assert any("duplicado" in v.message for v in violations)


def test_glossary_block_rule_rejects_duplicates_and_warns_missing_cognitive_peg() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    entries = [
        GlossaryEntry(term=Wikilink.parse(raw="[[Soberania]]"), definition="Poder supremo sem separador mnemonico."),
        GlossaryEntry(term=Wikilink.parse(raw="[[soberania]]"), definition="Duplicado — analogia."),
        GlossaryEntry(term=Wikilink.parse(raw="[[Governo]]"), definition="Definicao — analogia."),
        GlossaryEntry(term=Wikilink.parse(raw="[[Povo]]"), definition="Definicao — analogia."),
        GlossaryEntry(term=Wikilink.parse(raw="[[Territorio]]"), definition="Definicao — analogia."),
    ]
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=note.body.link_entries,
            glossary_entries=entries,
        ),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = GlossaryBlockRule(min_items=5).evaluate(note=bad_note, context=context)

    # Assert
    errors = [v for v in violations if v.severity == ViolationSeverity.ERROR]
    warnings = [v for v in violations if v.severity == ViolationSeverity.WARNING]
    assert len(errors) == 1
    assert "duplicado" in errors[0].message
    assert len(warnings) == 1
    assert "separador mnemonico" in warnings[0].message


def test_body_length_rule_enforces_1000_error_and_8000_warning_floor() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    rule = BodyLengthRule()

    # Act 1: 500 chars -> ERROR
    short_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text="# Estado\n\n" + ("a" * 500), h1_title="Estado", h1_subtitle=None, prose="a" * 500),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    short_res = rule.evaluate(note=short_note, context=context)
    assert len(short_res) == 1
    assert short_res[0].severity == ViolationSeverity.ERROR

    # Act 2: 2000 chars -> WARNING (below 8000 depth floor)
    mid_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text="# Estado\n\n" + ("a" * 2000), h1_title="Estado", h1_subtitle=None, prose="a" * 2000),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    mid_res = rule.evaluate(note=mid_note, context=context)
    assert len(mid_res) == 1
    assert mid_res[0].severity == ViolationSeverity.WARNING
    assert "8000" in mid_res[0].message

    # Act 3: 8500 chars -> zero violations
    deep_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text="# Estado\n\n" + ("a" * 8500), h1_title="Estado", h1_subtitle=None, prose="a" * 8500),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    assert rule.evaluate(note=deep_note, context=context) == []


def test_no_emojis_rule_detects_emojis_in_prose_and_title() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    emoji_note = Note(
        metadata=NoteMetadata(
            id=note.metadata.id,
            title="Estado \U0001f680",
            abstract=note.metadata.abstract,
            date=note.metadata.date,
            language=note.metadata.language,
            tags=note.metadata.tags,
            alias=note.metadata.alias,
        ),
        body=NoteBody(
            raw_text="# Estado\n\nProsa com emoji \u2705.",
            h1_title="Estado",
            h1_subtitle=None,
            prose="Prosa com emoji \u2705.",
            link_entries=note.body.link_entries,
            glossary_entries=note.body.glossary_entries,
        ),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = NoEmojisRule().evaluate(note=emoji_note, context=context)

    # Assert
    assert len(violations) == 2
    assert {v.field for v in violations} == {"title", "body"}


def test_title_consistency_rule_rejects_subtitle_in_frontmatter_and_h1_mismatch() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    bad_note = Note(
        metadata=NoteMetadata(
            id=note.metadata.id,
            title="Estado: Conceito Geral",
            abstract=note.metadata.abstract,
            date=note.metadata.date,
            language=note.metadata.language,
            tags=note.metadata.tags,
            alias=note.metadata.alias,
        ),
        body=note.body,
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = TitleConsistencyRule().evaluate(note=bad_note, context=context)

    # Assert
    assert len(violations) == 2
    assert {v.field for v in violations} == {"title", "h1_title"}


def test_column_zero_delimiters_rule_rejects_indented_delimiters_outside_code() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    raw = "# Estado\n\n```markdown\n  %% link-block\n  %%\n```\n\n  %% link-block\n- [[A]]: Descricao.\n  %%\n"
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=raw, h1_title="Estado", h1_subtitle=None, prose="Prosa."),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = ColumnZeroDelimitersRule().evaluate(note=bad_note, context=context)

    # Assert
    assert len(violations) == 2
    assert all(v.rule_name == "ColumnZeroDelimitersRule" for v in violations)


def test_mermaid_quoted_labels_rule_enforces_double_quotes() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    valid_mermaid = '```mermaid\nflowchart TD\n    A["Inicio"] -->|"Sim"| B{"Valido?"}\n```'
    invalid_mermaid = "```mermaid\nflowchart TD\n    A[Inicio] -->|Sim| B{Valido?}\n```"

    valid_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=f"# Estado\n\n{valid_mermaid}", h1_title="Estado", h1_subtitle=None, prose=valid_mermaid),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    invalid_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=f"# Estado\n\n{invalid_mermaid}", h1_title="Estado", h1_subtitle=None, prose=invalid_mermaid),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )
    rule = MermaidQuotedLabelsRule()

    # Act & Assert
    assert rule.evaluate(note=valid_note, context=context) == []
    violations = rule.evaluate(note=invalid_note, context=context)
    assert len(violations) == 3
    assert all(v.severity == ViolationSeverity.ERROR for v in violations)


def test_callout_constraints_rule_enforces_limit_and_allowed_types() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    prose = "> [!NOTE]\n> ok\n\n> [!INFO]\n> ok\n\n> [!WARNING]\n> ok\n\n> [!TIP]\n> ok\n\n> [!DANGER]\n> bad\n"
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(raw_text=f"# Estado\n\n{prose}", h1_title="Estado", h1_subtitle=None, prose=prose),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = CalloutConstraintsRule(max_callouts=4).evaluate(note=bad_note, context=context)

    # Assert
    assert len(violations) == 2
    assert any("DANGER" in v.message for v in violations)
    assert any("limite maximo de 4" in v.message for v in violations)


def test_link_block_anchors_rule_rejects_vague_duplicate_and_self_links() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    bad_links = [
        LinkEntry(target=Wikilink.parse(raw="[[20260530121554.estado]]"), description="Auto referencia invalida"),
        LinkEntry(target=Wikilink.parse(raw="[[20260530122128.governo]]"), description="see also"),
        LinkEntry(target=Wikilink.parse(raw="[[20260530122128.governo]]"), description="Entrada duplicada"),
        LinkEntry(target=Wikilink.parse(raw="[[20260530124000.servico-publico]]"), description="Atividade estatal."),
        LinkEntry(target=Wikilink.parse(raw="[[20260530124500.interesse-coletivo]]"), description="Finalidade publica."),
    ]
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=bad_links,
            glossary_entries=note.body.glossary_entries,
        ),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = LinkBlockAnchorsRule(min_links=5).evaluate(note=bad_note, context=PolicyContext(target_folder=VaultFolder.NOTES))

    # Assert
    assert any("Auto-link" in v.message for v in violations)
    assert any("vaga" in v.message for v in violations)
    assert any("duplicado" in v.message for v in violations)


def test_glossary_block_rule_rejects_duplicates_and_warns_missing_cognitive_peg() -> None:
    # Arrange
    note, context = create_valid_permanent_note()
    entries = [
        GlossaryEntry(term=Wikilink.parse(raw="[[Soberania]]"), definition="Poder supremo sem separador mnemonico."),
        GlossaryEntry(term=Wikilink.parse(raw="[[soberania]]"), definition="Duplicado — analogia."),
        GlossaryEntry(term=Wikilink.parse(raw="[[Governo]]"), definition="Definicao — analogia."),
        GlossaryEntry(term=Wikilink.parse(raw="[[Povo]]"), definition="Definicao — analogia."),
        GlossaryEntry(term=Wikilink.parse(raw="[[Territorio]]"), definition="Definicao — analogia."),
    ]
    bad_note = Note(
        metadata=note.metadata,
        body=NoteBody(
            raw_text=note.body.raw_text,
            h1_title=note.body.h1_title,
            h1_subtitle=note.body.h1_subtitle,
            prose=note.body.prose,
            link_entries=note.body.link_entries,
            glossary_entries=entries,
        ),
        slug=note.slug,
        folder=VaultFolder.NOTES,
    )

    # Act
    violations = GlossaryBlockRule(min_items=5).evaluate(note=bad_note, context=context)

    # Assert
    errors = [v for v in violations if v.severity == ViolationSeverity.ERROR]
    warnings = [v for v in violations if v.severity == ViolationSeverity.WARNING]
    assert len(errors) == 1
    assert "duplicado" in errors[0].message
    assert len(warnings) == 1
    assert "separador mnemonico" in warnings[0].message
