"""Unit tests for domain value objects and monotonic id generator."""

from __future__ import annotations

import pytest

from slipbox.domain.value_objects import MonotonicIdGenerator, NoteAbstract, NoteId, Slug, Tag, TimestampDate, Wikilink


def test_note_id_accepts_valid_14_digits() -> None:
    # Arrange & Act
    note_id = NoteId(value="20260530121554")

    # Assert
    assert str(note_id) == "20260530121554"
    assert note_id.value == "20260530121554"


@pytest.mark.parametrize(
    "invalid_id",
    [
        "2026053012155",
        "202605301215541",
        "2026053012155a",
        "",
        "abcdefghijklmn",
    ],
)
def test_note_id_rejects_invalid_values(invalid_id: str) -> None:
    # Arrange & Act & Assert
    with pytest.raises(ValueError, match="NoteId must contain exactly 14 numeric digits"):
        NoteId(value=invalid_id)


def test_monotonic_id_generator_produces_strictly_ascending_ids() -> None:
    # Arrange
    generator = MonotonicIdGenerator()

    # Act
    ids = [generator.generate() for _ in range(50)]

    # Assert
    assert len(ids) == 50
    for i in range(len(ids) - 1):
        assert ids[i].value < ids[i + 1].value
        assert len(ids[i].value) == 14
        assert ids[i].value.isdigit()


def test_slug_from_title_normalizes_accents_and_punctuation() -> None:
    # Arrange
    raw_title = "Administração Pública & Teoria Geral do Estado!"

    # Act
    slug = Slug.from_title(title=raw_title)

    # Assert
    assert slug.value == "administracao-publica-teoria-geral-do-estado"


def test_slug_validates_kebab_case() -> None:
    # Arrange & Act
    slug = Slug(value="estado-moderno-123")

    # Assert
    assert slug.value == "estado-moderno-123"


@pytest.mark.parametrize(
    "invalid_slug",
    [
        "Estado-Moderno",
        "estado_moderno",
        "estado moderno",
        "-estado",
        "estado-",
        "",
    ],
)
def test_slug_rejects_invalid_formats(invalid_slug: str) -> None:
    # Arrange & Act & Assert
    with pytest.raises(ValueError, match="Slug must be non-empty kebab-case"):
        Slug(value=invalid_slug)


def test_note_abstract_validates_length_boundaries() -> None:
    # Arrange
    valid_text = "Conceito fundamental de pessoa jurídica de direito público dotada de soberania territorial, povo e governo autônomo, estruturando as relações de poder."

    # Act
    abstract = NoteAbstract(value=valid_text)

    # Assert
    assert 100 <= len(abstract.value) <= 300
    assert abstract.value == valid_text


def test_note_abstract_rejects_text_too_short() -> None:
    # Arrange
    short_text = "Curto demais para ser um abstract válido de nota permanente."

    # Act & Assert
    with pytest.raises(ValueError, match="NoteAbstract must contain between 100 and 300 characters"):
        NoteAbstract(value=short_text)


def test_note_abstract_rejects_text_too_long() -> None:
    # Arrange
    long_text = "A" * 301

    # Act & Assert
    with pytest.raises(ValueError, match="NoteAbstract must contain between 100 and 300 characters"):
        NoteAbstract(value=long_text)


def test_timestamp_date_matches_note_id() -> None:
    # Arrange
    timestamp = TimestampDate(value="2026-05-30 12:15:54")
    matching_id = NoteId(value="20260530121554")
    divergent_id = NoteId(value="20260530121555")

    # Act & Assert
    assert timestamp.matches_id(note_id=matching_id) is True
    assert timestamp.matches_id(note_id=divergent_id) is False


def test_timestamp_date_rejects_invalid_format() -> None:
    # Arrange & Act & Assert
    with pytest.raises(ValueError, match="TimestampDate must follow 'YYYY-MM-DD HH:MM:SS' format"):
        TimestampDate(value="30/05/2026 12:15:54")


def test_wikilink_parses_file_reference() -> None:
    # Arrange & Act
    link = Wikilink.parse(raw="[[20260530121554.estado|Estado]]")

    # Assert
    assert link.target == "20260530121554.estado"
    assert link.alias == "Estado"
    assert link.is_file_reference is True
    assert link.is_placeholder is False
    assert link.extract_note_id() == NoteId(value="20260530121554")


def test_wikilink_parses_conceptual_placeholder() -> None:
    # Arrange & Act
    link = Wikilink.parse(raw="[[Soberania]]")

    # Assert
    assert link.target == "Soberania"
    assert link.alias is None
    assert link.is_file_reference is False
    assert link.is_placeholder is True
    assert link.extract_note_id() is None


def test_tag_validates_and_normalizes() -> None:
    # Arrange & Act
    tag = Tag(value="direito-administrativo")
    hierarchical_tag = Tag(value="teoria/estado-geral")

    # Assert
    assert tag.value == "direito-administrativo"
    assert hierarchical_tag.value == "teoria/estado-geral"


@pytest.mark.parametrize(
    "invalid_tag",
    [
        "Direito",
        "direito_administrativo",
        "#direito",
        "direito administrativo",
        "",
    ],
)
def test_tag_rejects_invalid_formats(invalid_tag: str) -> None:
    # Arrange & Act & Assert
    with pytest.raises(ValueError, match="Tag must be lowercase kebab-case"):
        Tag(value=invalid_tag)


def test_tag_create_normalizes_various_formats() -> None:
    assert Tag.create("metodologia_cientifica") == Tag(value="metodologia-cientifica")
    assert Tag.create("Direito") == Tag(value="direito")
    assert Tag.create("ciências-militares") == Tag(value="ciencias-militares")
    assert Tag.create("#seguranca") == Tag(value="seguranca")
    assert Tag.create("None") is None
    assert Tag.create("") is None
