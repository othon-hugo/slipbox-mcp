"""Unit tests for block-level update commands (links and glossary)."""

from __future__ import annotations

from pathlib import Path

from slipbox.application.commands.blocks import (
    AddGlossaryTermsBatchUseCase,
    AddGlossaryTermUseCase,
    AddNoteLinksBatchUseCase,
    AddNoteLinkUseCase,
    RemoveGlossaryTermUseCase,
    RemoveNoteLinkUseCase,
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
from slipbox.infrastructure.filesystem.repository import FilesystemNoteRepository
from slipbox.infrastructure.parser.engine import AstEngine
from slipbox.infrastructure.parser.serializer import AstSerializer


def setup_block_test_env(tmp_path: Path) -> tuple[FilesystemNoteRepository, SQLiteEventProjector, Note]:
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
        title="Direito",
        abstract=NoteAbstract(value="A" * 120),
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[Tag(value="direito")],
    )
    body = NoteBody(
        raw_text="# Direito\n\nProsa sobre direito.",
        h1_title="Direito",
        h1_subtitle=None,
        prose="Prosa sobre direito.",
        link_entries=[],
        glossary_entries=[],
    )
    note = Note(metadata=metadata, body=body, slug=Slug(value="direito"), folder=VaultFolder.NOTES)
    note_repo.save(note=note)
    projector.project_note(note=note)

    return note_repo, projector, note


def test_add_and_remove_link(tmp_path: Path) -> None:
    note_repo, projector, _note = setup_block_test_env(tmp_path)
    add_link_uc = AddNoteLinkUseCase(note_repository=note_repo, projector=projector)
    remove_link_uc = RemoveNoteLinkUseCase(note_repository=note_repo, projector=projector)

    # 1. Add link
    add_res = add_link_uc.execute(
        identifier="20260530121554",
        target="[[20260530122000.estado]]",
        description="conceito de estado",
    )
    assert add_res.success is True
    assert add_res.data is not None
    assert len(add_res.data.link_entries) == 1

    reloaded = note_repo.find_by_id(NoteId(value="20260530121554"))
    assert reloaded is not None
    assert len(reloaded.body.link_entries) == 1
    assert reloaded.body.link_entries[0].description == "conceito de estado"

    # Duplicate link should fail
    dup_res = add_link_uc.execute(
        identifier="20260530121554",
        target="[[20260530122000.estado]]",
    )
    assert dup_res.success is False

    # 2. Remove link
    rem_res = remove_link_uc.execute(
        identifier="20260530121554",
        target="[[20260530122000.estado]]",
    )
    assert rem_res.success is True
    assert rem_res.data is not None
    assert len(rem_res.data.link_entries) == 0

    reloaded_after_del = note_repo.find_by_id(NoteId(value="20260530121554"))
    assert reloaded_after_del is not None
    assert len(reloaded_after_del.body.link_entries) == 0


def test_add_and_remove_glossary_term(tmp_path: Path) -> None:
    note_repo, projector, _note = setup_block_test_env(tmp_path)
    add_term_uc = AddGlossaryTermUseCase(note_repository=note_repo, projector=projector)
    remove_term_uc = RemoveGlossaryTermUseCase(note_repository=note_repo, projector=projector)

    # 1. Add term
    add_res = add_term_uc.execute(
        identifier="20260530121554",
        term="[[Norma]]",
        definition="Regra de conduta imperativa e coercitiva.",
    )
    assert add_res.success is True
    assert add_res.data is not None
    assert len(add_res.data.glossary_entries) == 1

    # 2. Remove term
    rem_res = remove_term_uc.execute(
        identifier="20260530121554",
        term="Norma",
    )
    assert rem_res.success is True
    assert rem_res.data is not None
    assert len(rem_res.data.glossary_entries) == 0


def test_batch_add_note_links_and_glossary_terms(tmp_path: Path) -> None:
    # Arrange
    note_repo, projector, _note = setup_block_test_env(tmp_path)
    links_batch_uc = AddNoteLinksBatchUseCase(note_repository=note_repo, projector=projector)
    terms_batch_uc = AddGlossaryTermsBatchUseCase(note_repository=note_repo, projector=projector)

    # Act
    links_res = links_batch_uc.execute(
        identifier="20260530121554",
        links={
            "20260530122000.estado": "Entidade soberana.",
            "20260530122100.governo": "Orgao diretor.",
        },
    )
    terms_res = terms_batch_uc.execute(
        identifier="20260530121554",
        terms={
            "Norma": "Regra imperativa — trilho juridico.",
            "Sancao": "Consequencia coercitiva — freio institucional.",
        },
    )

    # Assert
    assert links_res.success is True
    assert links_res.data is not None
    assert links_res.data.links_count == 2
    assert terms_res.success is True
    assert terms_res.data is not None
    assert terms_res.data.glossary_count == 2
