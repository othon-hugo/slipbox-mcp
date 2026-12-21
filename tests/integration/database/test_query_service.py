"""Integration tests for SQLiteQueryService."""

from __future__ import annotations

from pathlib import Path

from slipbox.domain.enums import FolderScope, SupportedLanguage, VaultFolder
from slipbox.domain.models import (
    LinkEntry,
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
    Wikilink,
)
from slipbox.infrastructure.database.connection import DatabaseConnectionManager
from slipbox.infrastructure.database.projector import SQLiteEventProjector
from slipbox.infrastructure.database.query_service import SQLiteQueryService
from slipbox.infrastructure.database.schema import initialize_schema


def create_note_helper(
    note_id_str: str,
    title: str,
    slug_str: str,
    folder: VaultFolder,
    tags: list[str],
    links: list[str],
) -> Note:
    metadata = NoteMetadata(
        id=NoteId(value=note_id_str),
        title=title,
        abstract=NoteAbstract(value="Conceito juridico de pessoa publica dotada de territorio e povo soberano com poder politico soberano."),
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[Tag(value=t) for t in tags],
        alias=[],
    )
    body = NoteBody(
        raw_text=f"# {title}\n\nConteudo da nota sobre {title}.",
        h1_title=title,
        h1_subtitle=None,
        prose=f"Conteudo da nota sobre {title}.",
        link_entries=[LinkEntry(target=Wikilink.parse(raw=f"[[{target}]]"), description="referencia") for target in links],
        glossary_entries=[],
    )

    return Note(metadata=metadata, body=body, slug=Slug(value=slug_str), folder=folder)


def test_query_service_searches_notes_by_query_and_folder(tmp_path: Path) -> None:
    # Arrange
    manager = DatabaseConnectionManager(db_path=tmp_path / ".slipbox.db")
    with manager.get_connection() as conn:
        initialize_schema(connection=conn)
    projector = SQLiteEventProjector(connection_manager=manager)
    query_service = SQLiteQueryService(connection_manager=manager)

    note1 = create_note_helper("20260530121554", "Teoria do Estado", "teoria-do-estado", VaultFolder.NOTES, ["direito"], [])
    note2 = create_note_helper("20260530122000", "Administracao Publica", "administracao-publica", VaultFolder.INBOX, ["gestao"], [])
    projector.project_note(note=note1)
    projector.project_note(note=note2)

    # Act: search only notes folder
    results = query_service.search_notes(query="Estado", folder=FolderScope.NOTES)

    # Assert
    assert len(results) == 1
    assert results[0]["id"] == "20260530121554"
    assert results[0]["title"] == "Teoria do Estado"


def test_query_service_finds_backlinks(tmp_path: Path) -> None:
    # Arrange
    manager = DatabaseConnectionManager(db_path=tmp_path / ".slipbox.db")
    with manager.get_connection() as conn:
        initialize_schema(connection=conn)
    projector = SQLiteEventProjector(connection_manager=manager)
    query_service = SQLiteQueryService(connection_manager=manager)

    note1 = create_note_helper("20260530121554", "Governo", "governo", VaultFolder.NOTES, [], ["20260530122000.estado"])
    note2 = create_note_helper("20260530122000", "Estado", "estado", VaultFolder.NOTES, [], [])
    projector.project_note(note=note1)
    projector.project_note(note=note2)

    # Act
    backlinks = query_service.get_incoming_connections(target_identifier="20260530122000.estado")

    # Assert
    assert len(backlinks) == 1
    assert backlinks[0]["source_id"] == "20260530121554"


def test_query_service_computes_vault_health_metrics(tmp_path: Path) -> None:
    # Arrange
    manager = DatabaseConnectionManager(db_path=tmp_path / ".slipbox.db")
    with manager.get_connection() as conn:
        initialize_schema(connection=conn)
    projector = SQLiteEventProjector(connection_manager=manager)
    query_service = SQLiteQueryService(connection_manager=manager)

    note1 = create_note_helper("20260530121554", "Estado", "estado", VaultFolder.NOTES, ["direito"], [])
    note2 = create_note_helper("20260530122000", "Governo", "governo", VaultFolder.INBOX, ["politica"], [])
    projector.project_note(note=note1)
    projector.project_note(note=note2)

    # Act
    health = query_service.inspect_vault_health()

    # Assert
    assert health["total_notes"] == 2
    assert health["notes_by_folder"]["notes"] == 1
    assert health["notes_by_folder"]["inbox"] == 1


def test_query_service_search_notes_compact_and_slug_ending_in_d(tmp_path: Path) -> None:
    # Arrange
    manager = DatabaseConnectionManager(db_path=tmp_path / ".slipbox.db")
    with manager.get_connection() as conn:
        initialize_schema(connection=conn)
    projector = SQLiteEventProjector(connection_manager=manager)
    query_service = SQLiteQueryService(connection_manager=manager)

    note_be = create_note_helper("20260812170537", "Back End", "back-end", VaultFolder.NOTES, ["compiladores"], [])
    note_src = create_note_helper("20260812170600", "Compilador", "compilador", VaultFolder.NOTES, ["compiladores"], ["20260812170537.back-end"])
    projector.project_note(note=note_be)
    projector.project_note(note=note_src)

    # Act
    compact = query_service.search_notes(query="Back End", include_abstract=False)
    full = query_service.search_notes(query="Back End", include_abstract=True)
    backlinks = query_service.get_incoming_connections(target_identifier="20260812170537.back-end")

    # Assert
    assert len(compact) == 1
    assert "abstract" not in compact[0]
    assert set(compact[0].keys()) == {"id", "slug", "title", "folder", "relative_path"}
    assert "abstract" in full[0]
    assert len(backlinks) == 1
    assert backlinks[0]["source_id"] == "20260812170600"
