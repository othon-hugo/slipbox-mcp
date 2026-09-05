"""Integration tests for FilesystemNoteRepository and FilesystemCanvasRepository."""

from __future__ import annotations

from pathlib import Path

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
from slipbox.infrastructure.config import SlipboxConfig
from slipbox.infrastructure.filesystem.repository import (
    FilesystemCanvasRepository,
    FilesystemNoteRepository,
)
from slipbox.infrastructure.parser.engine import AstEngine
from slipbox.infrastructure.parser.serializer import AstSerializer


def create_sample_note(
    note_id_str: str = "20260530121554",
    title: str = "Estado",
    slug_str: str = "estado",
    folder: VaultFolder = VaultFolder.INBOX,
) -> Note:
    metadata = NoteMetadata(
        id=NoteId(value=note_id_str),
        title=title,
        abstract=NoteAbstract(
            value="Conceito juridico de pessoa publica dotada de territorio e povo soberano com poder politico soberano e organizacao estatal."
        ),
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[Tag(value="direito")],
        alias=["State"],
    )
    body = NoteBody(
        raw_text=f"# {title}\n\nCorpo da nota.",
        h1_title=title,
        h1_subtitle=None,
        prose="Corpo da nota.",
        link_entries=[],
        glossary_entries=[],
    )

    return Note(metadata=metadata, body=body, slug=Slug(value=slug_str), folder=folder)


def test_repository_saves_and_finds_by_id(empty_vault_dir: Path) -> None:
    # Arrange
    config = SlipboxConfig(vault_root=empty_vault_dir)
    parser = AstEngine()
    serializer = AstSerializer()
    repo = FilesystemNoteRepository(config=config, parser=parser, serializer=serializer)
    note = create_sample_note(note_id_str="20260530121554", folder=VaultFolder.INBOX)

    # Act
    repo.save(note=note)
    found = repo.find_by_id(note_id=NoteId(value="20260530121554"))

    # Assert
    assert found is not None
    assert found.metadata.id == note.metadata.id
    assert found.metadata.title == note.metadata.title
    assert found.folder == VaultFolder.INBOX
    assert (empty_vault_dir / "inbox" / "20260530121554.estado.md").exists()


def test_repository_moves_note_between_folders(empty_vault_dir: Path) -> None:
    # Arrange
    config = SlipboxConfig(vault_root=empty_vault_dir)
    repo = FilesystemNoteRepository(config=config, parser=AstEngine(), serializer=AstSerializer())
    note = create_sample_note(note_id_str="20260530121554", folder=VaultFolder.INBOX)
    repo.save(note=note)

    # Act
    moved = repo.move(note=note, destination=VaultFolder.NOTES)

    # Assert
    assert moved.folder == VaultFolder.NOTES
    assert not (empty_vault_dir / "inbox" / "20260530121554.estado.md").exists()
    assert (empty_vault_dir / "notes" / "20260530121554.estado.md").exists()


def test_repository_detects_slug_collision_across_folders(empty_vault_dir: Path) -> None:
    # Arrange
    config = SlipboxConfig(vault_root=empty_vault_dir)
    repo = FilesystemNoteRepository(config=config, parser=AstEngine(), serializer=AstSerializer())

    note1 = create_sample_note(note_id_str="20260530121554", slug_str="estado", folder=VaultFolder.INBOX)
    note2 = create_sample_note(note_id_str="20260530122000", slug_str="estado", folder=VaultFolder.ARCHIVE)
    repo.save(note=note1)
    repo.save(note=note2)

    # Act
    matches = repo.find_by_slug(slug=Slug(value="estado"))

    # Assert
    assert len(matches) == 2
    matched_ids = {n.metadata.id.value for n in matches}
    assert matched_ids == {"20260530121554", "20260530122000"}


def test_repository_note_exists_queries_vault(empty_vault_dir: Path) -> None:
    # Arrange
    config = SlipboxConfig(vault_root=empty_vault_dir)
    repo = FilesystemNoteRepository(config=config, parser=AstEngine(), serializer=AstSerializer())
    note = create_sample_note(note_id_str="20260530121554", slug_str="estado", folder=VaultFolder.NOTES)
    repo.save(note=note)

    # Act & Assert
    assert repo.note_exists(target="20260530121554.estado") is True
    assert repo.note_exists(target="nonexistent-target") is False


def test_canvas_repository_saves_and_finds_by_slug(empty_vault_dir: Path) -> None:
    # Arrange
    config = SlipboxConfig(vault_root=empty_vault_dir)
    repo = FilesystemCanvasRepository(config=config)
    canvas = CanvasMap(
        title="Mapa Conceitual",
        slug=Slug(value="mapa-conceitual"),
        nodes=[CanvasNode(id="n1", type="text", text="Conceito Central")],
        edges=[CanvasEdge(id="e1", from_node="n1", to_node="n2")],
    )

    # Act
    repo.save(canvas=canvas)
    found = repo.find_by_slug(slug=Slug(value="mapa-conceitual"))

    # Assert
    assert found is not None
    assert found.title == "Mapa Conceitual"
    assert len(found.nodes) == 1
    assert len(found.edges) == 1
