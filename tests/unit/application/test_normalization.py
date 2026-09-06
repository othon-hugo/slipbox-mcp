"""Unit tests for the NormalizationService."""

from __future__ import annotations

from pathlib import Path

from slipbox.application.services.normalization import NormalizationService
from slipbox.domain.enums import SupportedLanguage, VaultFolder
from slipbox.domain.models import Note, NoteBody, NoteMetadata
from slipbox.domain.value_objects import (
    NoteAbstract,
    NoteId,
    Slug,
    Tag,
    TimestampDate,
)


def test_normalization_service_cleans_whitespace_and_formats(tmp_path: Path) -> None:
    # Arrange
    service = NormalizationService()
    metadata = NoteMetadata(
        id=NoteId(value="20260530121554"),
        title="  Estado  ",
        abstract=NoteAbstract(value="A" * 120),
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[Tag(value="direito-administrativo")],
        alias=["  State  "],
    )
    body = NoteBody(
        raw_text="# Estado\n\n\n\nParagrafo com muitas quebras.\n\n\n",
        h1_title="  Estado  ",
        h1_subtitle=None,
        prose="Paragrafo com muitas quebras.\n\n\n\nOutro paragrafo.",
        link_entries=[],
        glossary_entries=[],
    )
    note = Note(metadata=metadata, body=body, slug=Slug(value="estado"), folder=VaultFolder.NOTES)

    # Act
    normalized = service.normalize_note(note=note)

    # Assert
    assert normalized.metadata.title == "Estado"
    assert normalized.metadata.alias == ["State"]
    assert "\n\n\n" not in normalized.body.prose
