"""Integration tests for FilesystemNoteRepository and FilesystemCanvasRepository."""

from __future__ import annotations

import json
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
        abstract=NoteAbstract(value="Conceito juridico de pessoa publica dotada de territorio e povo soberano com poder politico soberano e organizacao estatal."),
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


def test_canvas_repository_loads_timestamp_prefixed_canvases(empty_vault_dir: Path) -> None:
    # Arrange
    config = SlipboxConfig(vault_root=empty_vault_dir)
    repo = FilesystemCanvasRepository(config=config)
    maps_dir = empty_vault_dir / "maps"
    maps_dir.mkdir(parents=True, exist_ok=True)
    canvas_file = maps_dir / "20260905171520.pipeline-de-compilacao.canvas"
    canvas_file.write_text(
        json.dumps(
            {
                "nodes": [{"id": "n1", "type": "text", "text": "Pipeline"}],
                "edges": [],
            }
        ),
        encoding="utf-8",
    )

    # Act
    canvases = repo.list_all()
    found = repo.find_by_slug(slug=Slug(value="pipeline-de-compilacao"))

    # Assert
    assert len(canvases) == 1
    assert canvases[0].slug.value == "pipeline-de-compilacao"
    assert found is not None
    assert found.slug.value == "pipeline-de-compilacao"


def test_note_repository_loads_unnormalized_slugs_safely(empty_vault_dir: Path) -> None:
    # Arrange
    config = SlipboxConfig(vault_root=empty_vault_dir)
    repo = FilesystemNoteRepository(config=config, parser=AstEngine(), serializer=AstSerializer())
    inbox_dir = empty_vault_dir / "inbox"
    inbox_dir.mkdir(parents=True, exist_ok=True)
    note_file = inbox_dir / "20260530121915.administração-pública.md"
    note_file.write_text(
        '---\nid: "20260530121915"\ntitle: "Administração Pública"\ndate: "2026-05-30 12:19:15"\nlanguage: "pt"\ntags: []\nalias: []\n---\n\n# Administração Pública\n\nConteúdo em prosa da nota.\n',
        encoding="utf-8",
    )

    # Act
    notes = repo.list_all()

    # Assert
    assert len(notes) == 1
    assert notes[0].slug.value == "administracao-publica"


def test_note_repository_and_resolver_preserve_slugs_ending_in_d_or_m(empty_vault_dir: Path) -> None:
    from slipbox.application.dtos import resolve_note_identifier

    # Arrange
    config = SlipboxConfig(vault_root=empty_vault_dir)
    config.ensure_vault_structure()
    repo = FilesystemNoteRepository(config=config, parser=AstEngine(), serializer=AstSerializer())

    note_d = create_sample_note(note_id_str="20260812170537", slug_str="middle-end", folder=VaultFolder.NOTES)
    note_m = create_sample_note(note_id_str="20260812170628", slug_str="datum", folder=VaultFolder.NOTES)
    repo.save(note=note_d)
    repo.save(note=note_m)

    # Act & Assert
    assert repo.note_exists("20260812170537.middle-end") is True
    assert repo.note_exists("20260812170628.datum") is True
    assert resolve_note_identifier(identifier="middle-end", repository=repo).metadata.id.value == "20260812170537"
    assert resolve_note_identifier(identifier="datum", repository=repo).metadata.id.value == "20260812170628"
