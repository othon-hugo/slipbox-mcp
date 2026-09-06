"""Unit tests for inspection, tracing, and audit queries."""

from __future__ import annotations

from pathlib import Path

from slipbox.application.queries.audit import AuditNoteUseCase
from slipbox.application.queries.inspection import InspectNoteUseCase
from slipbox.domain.enums import SupportedLanguage, VaultFolder
from slipbox.domain.models import (
    GlossaryEntry,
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
from slipbox.infrastructure.config import SlipboxConfig
from slipbox.infrastructure.database.connection import DatabaseConnectionManager
from slipbox.infrastructure.database.projector import SQLiteEventProjector
from slipbox.infrastructure.database.query_service import SQLiteQueryService
from slipbox.infrastructure.database.schema import initialize_schema
from slipbox.infrastructure.filesystem.repository import FilesystemNoteRepository
from slipbox.infrastructure.parser.engine import AstEngine
from slipbox.infrastructure.parser.serializer import AstSerializer


def setup_query_env(tmp_path: Path) -> tuple[FilesystemNoteRepository, SQLiteQueryService, Note]:
    config = SlipboxConfig(vault_root=tmp_path / "vault")
    config.ensure_vault_structure()

    parser = AstEngine()
    serializer = AstSerializer()
    note_repo = FilesystemNoteRepository(config=config, parser=parser, serializer=serializer)

    db_mgr = DatabaseConnectionManager(db_path=config.db_path)
    with db_mgr.get_connection() as conn:
        initialize_schema(connection=conn)
    projector = SQLiteEventProjector(connection_manager=db_mgr)
    query_service = SQLiteQueryService(connection_manager=db_mgr)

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
        raw_text="# Estado: Teoria\n\n## Elementos\n\nProsa sobre elementos do Estado.",
        h1_title="Estado",
        h1_subtitle="Teoria",
        prose="## Elementos\n\nProsa sobre elementos do Estado.",
        link_entries=[LinkEntry(target=Wikilink.parse(raw="[[20260530122128.governo]]"), description="orgao")],
        glossary_entries=[GlossaryEntry(term=Wikilink.parse(raw="[[Soberania]]"), definition="poder originario")],
    )
    note = Note(metadata=metadata, body=body, slug=Slug(value="estado"), folder=VaultFolder.NOTES)
    note_repo.save(note=note)
    projector.project_note(note=note)

    return note_repo, query_service, note


def test_inspect_note_returns_configured_fields_including_headings(tmp_path: Path) -> None:
    # Arrange
    note_repo, _query_service, _note = setup_query_env(tmp_path)
    use_case = InspectNoteUseCase(note_repository=note_repo)

    # Act: Request only headings and frontmatter
    result = use_case.execute(identifier="20260530121554", fields=["headings", "frontmatter"])

    # Assert
    assert result.success is True
    assert result.data is not None
    assert "headings" in result.data
    assert "frontmatter" in result.data
    assert any(h["title"] == "Elementos" and h["level"] == 2 for h in result.data["headings"])


def test_audit_note_evaluates_compliance(tmp_path: Path) -> None:
    # Arrange
    note_repo, _query_service, _note = setup_query_env(tmp_path)
    use_case = AuditNoteUseCase(note_repository=note_repo)

    # Act
    result = use_case.execute(identifier="20260530121554")

    # Assert
    assert result.success is True
    assert result.data is not None
    # Note has only 1 link and 1 glossary term, so it shouldn't satisfy PermanentNotePolicy
    assert result.data["is_satisfied"] is False
    assert len(result.data["violations"]) > 0
