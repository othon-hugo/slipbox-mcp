"""Unit tests for granular content and block update use cases."""

from __future__ import annotations

from pathlib import Path

from slipbox.application.commands.blocks import (
    AddNoteLinkUseCase,
    RemoveNoteLinkUseCase,
)
from slipbox.application.commands.updates import (
    PatchBodyPatternUseCase,
    UpdateAbstractUseCase,
    UpdateTitleUseCase,
)
from slipbox.domain.enums import SupportedLanguage, VaultFolder
from slipbox.domain.models import Note, NoteBody, NoteMetadata
from slipbox.domain.value_objects import (
    NoteAbstract,
    NoteId,
    Slug,
    Tag,
    TimestampDate,
)
from slipbox.infrastructure.config import SlipboxConfig
from slipbox.infrastructure.database.connection import DatabaseConnectionManager
from slipbox.infrastructure.database.projector import SQLiteEventProjector
from slipbox.infrastructure.database.schema import initialize_schema
from slipbox.infrastructure.filesystem.repository import (
    FilesystemNoteRepository,
)
from slipbox.infrastructure.parser.engine import AstEngine
from slipbox.infrastructure.parser.serializer import AstSerializer


def setup_note_environment(tmp_path: Path) -> tuple[FilesystemNoteRepository, SQLiteEventProjector, Note]:
    config = SlipboxConfig(vault_root=tmp_path / "vault")
    config.ensure_vault_structure()

    parser = AstEngine()
    serializer = AstSerializer()
    note_repo = FilesystemNoteRepository(config=config, parser=parser, serializer=serializer)

    db_mgr = DatabaseConnectionManager(db_path=config.db_path)
    with db_mgr.get_connection() as conn:
        initialize_schema(connection=conn)
    projector = SQLiteEventProjector(connection_manager=db_mgr)

    metadata = NoteMetadata(
        id=NoteId(value="20260530121554"),
        title="Estado",
        abstract=NoteAbstract(
            value="Conceito juridico de pessoa publica dotada de territorio e povo soberano com poder politico soberano."
        ),
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[Tag(value="direito")],
        alias=["State"],
    )
    body = NoteBody(
        raw_text="# Estado: Teoria Geral\n\nTexto original sobre o Estado.",
        h1_title="Estado",
        h1_subtitle="Teoria Geral",
        prose="Texto original sobre o Estado.",
        link_entries=[],
        glossary_entries=[],
    )
    note = Note(metadata=metadata, body=body, slug=Slug(value="estado"), folder=VaultFolder.INBOX)
    note_repo.save(note=note)
    projector.project_note(note=note)

    return note_repo, projector, note


def test_update_title_updates_frontmatter_and_h1_without_renaming_file(tmp_path: Path) -> None:
    # Arrange
    repo, projector, _note = setup_note_environment(tmp_path)
    use_case = UpdateTitleUseCase(note_repository=repo, projector=projector)

    # Act
    result = use_case.execute(identifier="20260530121554", new_title="Estado Moderno")

    # Assert
    assert result.success is True
    assert result.data is not None
    assert result.data.title == "Estado Moderno"
    assert result.data.h1_title == "Estado Moderno"
    assert result.data.slug == "estado"  # Filename slug untouched!


def test_update_abstract_validates_length(tmp_path: Path) -> None:
    # Arrange
    repo, projector, _note = setup_note_environment(tmp_path)
    use_case = UpdateAbstractUseCase(note_repository=repo, projector=projector)

    # Act: Too short abstract
    result_too_short = use_case.execute(identifier="20260530121554", new_abstract="Curto.")

    # Assert
    assert result_too_short.success is False
    assert len(result_too_short.validation_errors) == 1

    # Act: Valid abstract
    valid_text = (
        "Resumo novo expandido e explicativo sobre os elementos essenciais da teoria geral do Estado e soberania."
    )
    result_valid = use_case.execute(identifier="20260530121554", new_abstract=valid_text)
    assert result_valid.success is True
    assert result_valid.data is not None
    assert result_valid.data.abstract == valid_text


def test_patch_body_pattern_substitutes_in_prose(tmp_path: Path) -> None:
    # Arrange
    repo, projector, _note = setup_note_environment(tmp_path)
    use_case = PatchBodyPatternUseCase(note_repository=repo, projector=projector)

    # Act
    result = use_case.execute(
        identifier="20260530121554",
        pattern=r"original",
        replacement="revisado",
    )

    # Assert
    assert result.success is True
    assert result.data is not None
    assert "Texto revisado sobre o Estado." in result.data.body


def test_add_and_remove_note_link(tmp_path: Path) -> None:
    # Arrange
    repo, projector, _note = setup_note_environment(tmp_path)
    add_link_use_case = AddNoteLinkUseCase(note_repository=repo, projector=projector)
    remove_link_use_case = RemoveNoteLinkUseCase(note_repository=repo, projector=projector)

    # Act: Add link
    add_res = add_link_use_case.execute(
        source_id="20260530121554",
        target="20260530122128.governo",
        description="definicao de governo",
        bidirectional=False,
    )
    assert add_res.success is True
    assert add_res.data is not None
    assert len(add_res.data.link_entries) == 1

    # Act: Remove link
    rem_res = remove_link_use_case.execute(
        source_id="20260530121554",
        target="20260530122128.governo",
        bidirectional=False,
    )
    assert rem_res.success is True
    assert rem_res.data is not None
    assert len(rem_res.data.link_entries) == 0
