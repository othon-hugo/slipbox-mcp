"""
Tests for note validation and slug generation rules.
"""

from datetime import UTC, datetime

from slipbox_mcp.models import NoteDocument, NoteFrontmatter
from slipbox_mcp.validator import (
    build_filename,
    generate_formatted_date,
    generate_slug,
    generate_timestamp_id,
    is_valid_timestamp_id,
    validate_frontmatter,
    validate_permanent_note_integrity,
)


def test_generate_slug_with_portuguese_accents_produces_clean_kebab_case() -> None:
    # Arrange
    title = "Administração Pública & Órgãos de Decisão"

    # Act
    slug = generate_slug(text=title)

    # Assert
    assert slug == "administracao-publica-orgaos-de-decisao"


def test_generate_slug_with_special_characters_and_whitespace_collapses_hyphens() -> (
    None
):
    # Arrange
    title = "  --- Test: Special / Characters & More !!! --- "

    # Act
    slug = generate_slug(text=title)

    # Assert
    assert slug == "test-special-characters-more"


def test_generate_timestamp_id_and_formatted_date_from_known_datetime() -> None:
    # Arrange
    fixed_time = datetime(
        year=2026, month=8, day=31, hour=14, minute=30, second=45, tzinfo=UTC
    )

    # Act
    timestamp_id = generate_timestamp_id(now=fixed_time)
    formatted_date = generate_formatted_date(now=fixed_time)
    filename = build_filename(timestamp_id=timestamp_id, slug="meu-topico")

    # Assert
    assert timestamp_id == "20260831143045"
    assert formatted_date == "2026-08-31 14:30:45"
    assert filename == "20260831143045.meu-topico.md"


def test_generate_timestamp_id_default_uses_24_hour_format() -> None:
    # Act
    timestamp_id = generate_timestamp_id()
    formatted_date = generate_formatted_date()

    # Assert
    assert len(timestamp_id) == 14
    assert is_valid_timestamp_id(timestamp_id) is True
    # The formatted date must contain hours 00-23
    assert len(formatted_date) == 19
    hour_val = int(formatted_date[11:13])
    assert 0 <= hour_val <= 23


def test_is_valid_timestamp_id_with_valid_and_invalid_formats() -> None:
    # Arrange & Act & Assert
    assert is_valid_timestamp_id(id_str="20260530121138") is True
    assert is_valid_timestamp_id(id_str="20260530") is False
    assert is_valid_timestamp_id(id_str="2026-05-30-121138") is False
    assert is_valid_timestamp_id(id_str="abc12345678901") is False


def test_validate_frontmatter_detects_missing_required_fields() -> None:
    # Arrange
    invalid_fm = NoteFrontmatter(
        id="invalid-id",
        title="",
        date="",
        language="",
        tags=[],
        alias=[],
    )

    # Act
    errors = validate_frontmatter(frontmatter=invalid_fm)

    # Assert
    assert len(errors) >= 3
    assert any("id" in err for err in errors)
    assert any("title" in err for err in errors)
    assert any("date" in err for err in errors)


def test_validate_permanent_note_integrity_flags_missing_elements() -> None:
    # Arrange
    incomplete_fm = NoteFrontmatter(
        id="20260530121138",
        title="Nota Curta",
        date="2026-05-30 12:11:38",
        language="pt",
        tags=[],
        alias=[],
    )
    incomplete_doc = NoteDocument(
        id="20260530121138",
        slug="nota-curta",
        folder="notes",
        relative_path="notes/20260530121138.nota-curta.md",
        absolute_path="/tmp/notes/20260530121138.nota-curta.md",
        frontmatter=incomplete_fm,
        raw_content="Muito curta",
        h1_title="Nota Curta",
        h1_subtitle=None,
        body="Muito curta",
        link_block_raw=None,
        glossary_block_raw=None,
        wikilinks=[],
        char_count=11,
        is_valid_zettelkasten=True,
        validation_errors=[],
    )

    # Act
    errors = validate_permanent_note_integrity(doc=incomplete_doc, min_char_count=200)

    # Assert
    assert any("link-block" in err for err in errors)
    assert any("glossary-block" in err for err in errors)
    assert any("threshold" in err for err in errors)


def test_id_collision_avoidance_sequential_calls() -> None:
    # Arrange & Act: generate 5 IDs sequentially in the same second
    ids = [generate_timestamp_id() for _ in range(5)]

    # Assert: All generated IDs must be unique and strictly increasing
    assert len(set(ids)) == 5
    assert ids == sorted(ids)
