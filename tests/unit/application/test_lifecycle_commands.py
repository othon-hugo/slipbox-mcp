"""Unit tests for note lifecycle use cases."""

from __future__ import annotations

from pathlib import Path

from slipbox.application.commands.lifecycle import (
    CreateNoteDTO,
    CreateNoteUseCase,
    PromoteNoteUseCase,
    UnarchiveNoteUseCase,
)
from slipbox.domain.enums import SupportedLanguage, VaultFolder
from slipbox.domain.models import GlossaryEntry, LinkEntry, Note, NoteBody, NoteMetadata
from slipbox.domain.value_objects import (
    MonotonicIdGenerator,
    NoteAbstract,
    NoteId,
    Slug,
    TimestampDate,
    Wikilink,
)
from slipbox.infrastructure.config import SlipboxConfig
from slipbox.infrastructure.database.connection import DatabaseConnectionManager
from slipbox.infrastructure.database.projector import SQLiteEventProjector
from slipbox.infrastructure.database.schema import initialize_schema
from slipbox.infrastructure.filesystem.repository import (
    FilesystemCanvasRepository,
    FilesystemNoteRepository,
)
from slipbox.infrastructure.parser.engine import AstEngine
from slipbox.infrastructure.parser.serializer import AstSerializer


def setup_application(
    tmp_path: Path,
) -> tuple[FilesystemNoteRepository, FilesystemCanvasRepository, SQLiteEventProjector, SlipboxConfig]:
    config = SlipboxConfig(vault_root=tmp_path / "vault")
    config.ensure_vault_structure()

    parser = AstEngine()
    serializer = AstSerializer()
    note_repo = FilesystemNoteRepository(config=config, parser=parser, serializer=serializer)
    canvas_repo = FilesystemCanvasRepository(config=config)

    db_mgr = DatabaseConnectionManager(db_path=config.db_path)
    with db_mgr.get_connection() as conn:
        initialize_schema(connection=conn)
    projector = SQLiteEventProjector(connection_manager=db_mgr)

    return note_repo, canvas_repo, projector, config


def test_create_note_saves_in_inbox_with_monotonic_id(tmp_path: Path) -> None:
    # Arrange
    note_repo, _canvas_repo, projector, config = setup_application(tmp_path)
    id_gen = MonotonicIdGenerator()
    use_case = CreateNoteUseCase(note_repository=note_repo, projector=projector, id_generator=id_gen)

    dto = CreateNoteDTO(
        title="Estado",
        subtitle="Conceito",
        abstract=None,
        body="Prosa inicial curta.",
        language=SupportedLanguage.PT,
        tags=["direito"],
        alias=["State"],
        link_block={},
        glossary_block={},
    )

    # Act
    result = use_case.execute(dto=dto)

    # Assert
    assert result.success is True
    assert result.data is not None
    assert result.data.folder == "inbox"
    assert (config.inbox_dir / f"{result.data.id}.estado.md").exists()
    assert len(result.warnings) > 0  # Warnings for density gaps


def test_unarchive_note_strictly_moves_to_inbox(tmp_path: Path) -> None:
    # Arrange
    note_repo, _canvas_repo, projector, config = setup_application(tmp_path)
    # Manually place note in archive/
    metadata = NoteMetadata(
        id=NoteId(value="20260530121554"),
        title="Antigo",
        abstract=NoteAbstract(value="A" * 120),
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[],
        alias=[],
    )
    body = NoteBody(raw_text="# Antigo\n\nCorpo.", h1_title="Antigo", h1_subtitle=None, prose="Corpo.")
    note = Note(metadata=metadata, body=body, slug=Slug(value="antigo"), folder=VaultFolder.ARCHIVE)
    note_repo.save(note=note)
    projector.project_note(note=note)

    use_case = UnarchiveNoteUseCase(note_repository=note_repo, projector=projector)

    # Act
    result = use_case.execute(identifier="20260530121554")

    # Assert
    assert result.success is True
    assert result.data is not None
    assert result.data.folder == "inbox"
    assert (config.inbox_dir / "20260530121554.antigo.md").exists()
    assert not (config.archive_dir / "20260530121554.antigo.md").exists()


def test_create_note_emits_warning_for_inline_link_without_blocking(tmp_path: Path) -> None:
    # Arrange
    note_repo, _canvas_repo, projector, _config = setup_application(tmp_path)
    use_case = CreateNoteUseCase(
        note_repository=note_repo,
        projector=projector,
        id_generator=MonotonicIdGenerator(),
    )
    dto = CreateNoteDTO(
        title="Captura Rapida",
        body="Ideia conectada com [[Conceito]] e [referencia](notas/foo.md).",
        language=SupportedLanguage.PT,
    )

    # Act
    result = use_case.execute(dto=dto)

    # Assert
    assert result.success is True
    assert any("NoInlineLinksInBodyRule" in w for w in result.warnings)


def test_promote_note_blocks_when_inline_links_exist_in_prose(tmp_path: Path) -> None:
    # Arrange
    note_repo, _canvas_repo, projector, _config = setup_application(tmp_path)
    metadata = NoteMetadata(
        id=NoteId(value="20260530121554"),
        title="Estado",
        abstract=NoteAbstract(value="A" * 120),
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[],
        alias=[],
    )
    links = [LinkEntry(target=Wikilink.parse(raw=f"[[Conceito {i}]]"), description=f"Relacao conceitual {i}") for i in range(5)]
    glossary = [GlossaryEntry(term=Wikilink.parse(raw=f"[[Termo {i}]]"), definition=f"Definicao {i}") for i in range(5)]
    prose = ("Prosa substancial explicativa sobre o conceito. " * 6) + "Link indevido [[Conceito]] na prosa."
    note = Note(
        metadata=metadata,
        body=NoteBody(
            raw_text=f"# Estado\n\n{prose}",
            h1_title="Estado",
            h1_subtitle=None,
            prose=prose,
            link_entries=links,
            glossary_entries=glossary,
        ),
        slug=Slug(value="estado"),
        folder=VaultFolder.INBOX,
    )
    note_repo.save(note=note)
    projector.project_note(note=note)

    promote_uc = PromoteNoteUseCase(note_repository=note_repo, projector=projector)

    # Act
    result = promote_uc.execute(identifier="20260530121554")

    # Assert
    assert result.success is False
    assert any(err.rule == "NoInlineLinksInBodyRule" for err in result.validation_errors)
