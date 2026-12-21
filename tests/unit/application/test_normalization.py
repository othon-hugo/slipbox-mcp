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


def test_normalize_vault_filenames_renames_files_and_updates_references(tmp_path: Path) -> None:
    import json

    from slipbox.application.services.normalization import NormalizeVaultFilenamesUseCase
    from slipbox.infrastructure.config import SlipboxConfig

    # Arrange vault structure
    inbox = tmp_path / "inbox"
    notes = tmp_path / "notes"
    maps = tmp_path / "maps"
    inbox.mkdir()
    notes.mkdir()
    maps.mkdir()

    # Create unnormalized note in inbox
    unnorm_note = inbox / "20260530121915.administração-pública.md"
    unnorm_note.write_text(
        '---\nid: "20260530121915"\ntitle: "Administração Pública"\ndate: "2026-05-30 12:19:15"\nlanguage: "pt"\ntags: []\nalias: []\n---\n\n# Administração Pública\n\nProsa sobre administração pública.\n',
        encoding="utf-8",
    )

    # Create a note that references unnormalized note
    referencing_note = notes / "20260601100000.direito-administrativo.md"
    referencing_note.write_text(
        "---\n"
        'id: "20260601100000"\n'
        'title: "Direito Administrativo"\n'
        'date: "2026-06-01 10:00:00"\n'
        'language: "pt"\n'
        "tags: []\n"
        "alias: []\n"
        "---\n\n"
        "# Direito Administrativo\n\n"
        "Veja [[20260530121915.administração-pública]] e [[20260530121915.administração-pública|Admin]].\n"
        "Também [[administração-pública]].\n\n"
        "## Links\n"
        "- [[20260530121915.administração-pública]]: Conceito fundamental.\n",
        encoding="utf-8",
    )

    # Create canvas referencing unnormalized note
    canvas_path = maps / "20260905170000.mapa-geral.canvas"
    canvas_path.write_text(
        json.dumps(
            {
                "nodes": [
                    {
                        "id": "node1",
                        "type": "file",
                        "file": "inbox/20260530121915.administração-pública.md",
                    }
                ],
                "edges": [],
            }
        ),
        encoding="utf-8",
    )

    # Act
    config = SlipboxConfig(vault_root=tmp_path)
    use_case = NormalizeVaultFilenamesUseCase(config=config)
    result = use_case.execute()

    # Assert
    assert result.success is True
    assert result.data is not None
    assert result.data["renamed_count"] == 1

    # Check renamed file exists and old file is gone
    expected_new_path = inbox / "20260530121915.administracao-publica.md"
    assert expected_new_path.exists()
    assert not unnorm_note.exists()

    # Check referencing note updated wikilinks
    ref_content = referencing_note.read_text(encoding="utf-8")
    assert "[[20260530121915.administracao-publica]]" in ref_content
    assert "[[20260530121915.administracao-publica|Admin]]" in ref_content
    assert "[[administracao-publica]]" in ref_content
    assert "administração-pública" not in ref_content

    # Check canvas updated file reference
    canvas_data = json.loads(canvas_path.read_text(encoding="utf-8"))
    assert canvas_data["nodes"][0]["file"] == "inbox/20260530121915.administracao-publica.md"


def test_normalize_note_use_case_preserves_inline_links_and_warns(tmp_path: Path) -> None:
    from slipbox.application.services.normalization import NormalizeNoteUseCase
    from slipbox.infrastructure.config import SlipboxConfig
    from slipbox.infrastructure.filesystem.repository import FilesystemNoteRepository
    from slipbox.infrastructure.parser.engine import AstEngine
    from slipbox.infrastructure.parser.serializer import AstSerializer

    # Arrange
    config = SlipboxConfig(vault_root=tmp_path / "vault")
    config.ensure_vault_structure()
    repo = FilesystemNoteRepository(config=config, parser=AstEngine(), serializer=AstSerializer())
    metadata = NoteMetadata(
        id=NoteId(value="20260530121554"),
        title="Estado",
        abstract=NoteAbstract(value="A" * 120),
        date=TimestampDate(value="2026-05-30 12:15:54"),
        language=SupportedLanguage.PT,
        tags=[Tag(value="direito")],
        alias=[],
    )
    prose = "Prosa com [[Conceito]] inline.\n\n\n\nSegundo paragrafo."
    note = Note(
        metadata=metadata,
        body=NoteBody(
            raw_text=f"# Estado\n\n{prose}",
            h1_title="Estado",
            h1_subtitle=None,
            prose=prose,
            link_entries=[],
            glossary_entries=[],
        ),
        slug=Slug(value="estado"),
        folder=VaultFolder.INBOX,
    )
    repo.save(note=note)
    use_case = NormalizeNoteUseCase(note_repository=repo)

    # Act
    result = use_case.execute(identifier="20260530121554")

    # Assert: non-destructive on prose inline links, diagnostic warning emitted
    assert result.success is True
    assert any("NoInlineLinksInBodyRule" in w for w in result.warnings)
    reloaded = repo.find_by_id(note_id=NoteId(value="20260530121554"))
    assert reloaded is not None
    assert "[[Conceito]]" in reloaded.body.prose
    assert "\n\n\n" not in reloaded.body.prose
