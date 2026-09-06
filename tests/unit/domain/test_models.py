"""Unit tests for Note and Canvas domain models."""

from __future__ import annotations

from slipbox.domain.enums import SupportedLanguage, VaultFolder
from slipbox.domain.models import (
    CanvasEdge,
    CanvasMap,
    CanvasNode,
    Note,
    NoteBody,
    NoteMetadata,
)
from slipbox.domain.value_objects import (
    NoteAbstract,
    NoteId,
    Slug,
    Tag,
    TimestampDate,
)


def create_stub_metadata(
    note_id_str: str = "20260530121554",
    title: str = "Estado",
    abstract_str: str | None = None,
) -> NoteMetadata:
    abstract = (
        NoteAbstract(value=abstract_str)
        if abstract_str
        else NoteAbstract(
            value=(
                "Conceito fundamental de pessoa jurídica de direito público dotada de soberania territorial, povo e governo autônomo, estruturando as relações de poder."
            )
        )
    )

    return NoteMetadata(
        id=NoteId(value=note_id_str),
        title=title,
        abstract=abstract,
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[Tag(value="direito-administrativo"), Tag(value="teoria-geral")],
        alias=["State"],
    )


def test_note_computes_filename_and_relative_path() -> None:
    # Arrange
    metadata = create_stub_metadata(note_id_str="20260530121554", title="Estado")
    body = NoteBody(
        raw_text="# Estado: Conceito\n\nProsa de teste com mais de duzentos caracteres para satisfazer regras.",
        h1_title="Estado",
        h1_subtitle="Conceito",
        prose="Prosa de teste com mais de duzentos caracteres para satisfazer regras.",
        link_entries=[],
        glossary_entries=[],
    )

    # Act
    note = Note(
        metadata=metadata,
        body=body,
        slug=Slug(value="estado"),
        folder=VaultFolder.NOTES,
    )

    # Assert
    assert note.filename == "20260530121554.estado.md"
    assert note.relative_path == "notes/20260530121554.estado.md"
    assert note.is_permanent is True
    assert note.is_inbox is False
    assert note.is_archived is False


def test_note_folder_lifecycle_predicates() -> None:
    # Arrange
    metadata = create_stub_metadata()
    body = NoteBody(
        raw_text="# Titulo\n\nTexto",
        h1_title="Titulo",
        h1_subtitle=None,
        prose="Texto",
        link_entries=[],
        glossary_entries=[],
    )

    # Act
    inbox_note = Note(metadata=metadata, body=body, slug=Slug(value="titulo"), folder=VaultFolder.INBOX)
    archive_note = Note(metadata=metadata, body=body, slug=Slug(value="titulo"), folder=VaultFolder.ARCHIVE)

    # Assert
    assert inbox_note.is_inbox is True
    assert inbox_note.is_permanent is False
    assert archive_note.is_archived is True
    assert archive_note.is_permanent is False


def test_canvas_map_computes_relative_path_in_maps_directory() -> None:
    # Arrange
    node = CanvasNode(id="n1", type="file", file="notes/20260530121554.estado.md", x=0, y=0, width=250, height=150)
    edge = CanvasEdge(id="e1", from_node="n1", to_node="n2", label="conecta")

    # Act
    canvas = CanvasMap(
        title="Mapa do Estado",
        slug=Slug(value="mapa-do-estado"),
        nodes=[node],
        edges=[edge],
        language=SupportedLanguage.PT,
        tags=[Tag(value="mapas")],
    )

    # Assert
    assert canvas.filename == "mapa-do-estado.canvas"
    assert canvas.relative_path == "maps/mapa-do-estado.canvas"
    assert len(canvas.nodes) == 1
    assert len(canvas.edges) == 1
