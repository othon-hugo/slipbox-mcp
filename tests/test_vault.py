"""
Tests for SlipboxVault repository operations.
"""

from pathlib import Path

import pytest

from slipbox_mcp.exceptions import DuplicateNoteError, VaultValidationError
from slipbox_mcp.models import (
    CreateCanvasInput,
    CreateNoteInput,
    LinkNotesInput,
    NoteFolder,
    UnlinkNotesInput,
)
from slipbox_mcp.vault import SlipboxVault


def test_load_all_notes_returns_notes_across_all_folders(vault: SlipboxVault) -> None:
    # Arrange & Act
    notes = vault.load_all_notes(folder=NoteFolder.ALL)

    # Assert
    assert len(notes) == 4
    note_ids = {n.id for n in notes}
    assert "20260530121554" in note_ids
    assert "20260530121138" in note_ids
    assert "20260526143012" in note_ids
    assert "20260601090000" in note_ids


def test_get_note_by_id_and_by_filename_finds_correct_note(vault: SlipboxVault) -> None:
    # Arrange & Act
    by_id = vault.get_note(identifier="20260530121554")
    by_filename = vault.get_note(identifier="20260530121138.aparato-estatal.md")
    by_path = vault.get_note(identifier="notes/20260530121554.estado.md")

    # Assert
    assert by_id is not None
    assert by_id.frontmatter.title == "Estado"

    assert by_filename is not None
    assert by_filename.frontmatter.title == "Aparato Estatal"

    assert by_path is not None
    assert by_path.id == "20260530121554"


def test_create_note_writes_standardized_file_and_validates_frontmatter(
    vault: SlipboxVault,
) -> None:
    # Arrange
    payload = CreateNoteInput(
        title="Controle de Constitucionalidade",
        subtitle="Mecanismo de Compatibilidade",
        body="Verificacao de compatibilidade de norma com a Constituicao.",
        language="pt",
        tags=["direito-constitucional", "jurisdicao"],
        alias=["Controle Constitucional"],
        link_block={"20260530121554.estado": "relacao de poder"},
        glossary_block={"Supremacia Constitucional": "norma superior"},
    )

    # Act
    doc, rel_path = vault.create_note(payload=payload)

    # Assert
    assert doc.id is not None
    assert len(doc.id) == 14
    assert "controle-de-constitucionalidade" in rel_path
    assert rel_path.startswith("inbox/")
    assert doc.frontmatter.title == "Controle de Constitucionalidade"
    assert doc.frontmatter.tags == ["direito-constitucional", "jurisdicao"]

    created_file = vault.config.root_path / rel_path
    assert created_file.exists()


def test_create_note_always_lands_in_inbox_and_avoids_collisions(
    vault: SlipboxVault,
) -> None:
    # Arrange
    payload1 = CreateNoteInput(title="Nota Sequencial")
    payload2 = CreateNoteInput(title="Nota Sequencial")

    # Act
    doc1, path1 = vault.create_note(payload=payload1)
    doc2, path2 = vault.create_note(payload=payload2)

    # Assert
    assert path1.startswith("inbox/")
    assert path2.startswith("inbox/")
    assert doc1.id != doc2.id
    assert path1 != path2


def test_link_notes_with_existing_target_and_bidirectional(vault: SlipboxVault) -> None:
    # Arrange & Act
    payload = LinkNotesInput(
        source_id_or_path="20260530121138",
        target_slug_or_id="20260530121554",
        description="relacao estrutural",
        bidirectional=True,
    )
    updated_source = vault.link_notes(payload=payload)

    # Assert
    assert "20260530121554.estado" in updated_source.wikilinks

    target_doc = vault.get_note("20260530121554")
    assert target_doc is not None
    assert "20260530121138.aparato-estatal" in target_doc.wikilinks


def test_link_notes_with_placeholder_target(vault: SlipboxVault) -> None:
    # Arrange & Act
    payload = LinkNotesInput(
        source_id_or_path="20260530121554",
        target_slug_or_id="Conceito Inexistente",
        description="conceito futuro",
        bidirectional=False,
    )
    updated_source = vault.link_notes(payload=payload)

    # Assert
    assert "Conceito Inexistente" in updated_source.wikilinks


def test_unlink_notes_removes_link_from_block(vault: SlipboxVault) -> None:
    # Arrange: Link first
    link_payload = LinkNotesInput(
        source_id_or_path="20260530121554",
        target_slug_or_id="Conceito Temporario",
        description="temporario",
        bidirectional=False,
    )
    vault.link_notes(payload=link_payload)

    # Act: Unlink
    unlink_payload = UnlinkNotesInput(
        source_id_or_path="20260530121554",
        target_slug_or_id="Conceito Temporario",
        bidirectional=False,
    )
    updated = vault.unlink_notes(payload=unlink_payload)

    # Assert
    assert "Conceito Temporario" not in updated.wikilinks


def test_promote_note_moves_file_from_inbox_to_notes(vault: SlipboxVault) -> None:
    # Arrange
    inbox_file = vault.config.inbox_path / "20260530121138.aparato-estatal.md"
    assert inbox_file.exists()

    # Act
    promoted = vault.promote_note(note_id_or_path="20260530121138")

    # Assert
    assert promoted.folder == "notes"
    assert not inbox_file.exists()
    dest_file = vault.config.notes_path / "20260530121138.aparato-estatal.md"
    assert dest_file.exists()


def test_promote_note_raises_duplicate_if_target_exists(vault: SlipboxVault) -> None:
    # Arrange: note 20260530121138 exists in inbox/ and satisfies permanent validation
    # Pre-create target file in notes/ with the same standardized name
    notes_target = vault.config.notes_path / "20260530121138.aparato-estatal.md"
    notes_target.write_text("existing target", encoding="utf-8")

    # Act & Assert
    with pytest.raises(DuplicateNoteError):
        vault.promote_note(note_id_or_path="20260530121138")


def test_promote_note_raises_validation_error_for_invalid_note(vault: SlipboxVault) -> None:
    # Arrange: note 20260601090000 has no links/glossary
    # Act & Assert
    with pytest.raises(VaultValidationError) as exc_info:
        vault.promote_note(note_id_or_path="20260601090000")
    assert len(exc_info.value.errors) > 0


def test_demote_note_moves_file_from_notes_to_inbox(vault: SlipboxVault) -> None:
    # Arrange
    notes_file = vault.config.notes_path / "20260530121554.estado.md"
    assert notes_file.exists()

    # Act
    demoted = vault.demote_note(note_id_or_path="20260530121554")

    # Assert
    assert demoted.folder == "inbox"
    assert not notes_file.exists()
    dest_file = vault.config.inbox_path / "20260530121554.estado.md"
    assert dest_file.exists()


def test_demote_note_raises_duplicate_if_target_exists(vault: SlipboxVault) -> None:
    # Arrange: Note 20260526143012 exists in notes/
    inbox_file = vault.config.inbox_path / "20260526143012.distributed-locking.md"
    inbox_file.write_text("existing", encoding="utf-8")

    # Act & Assert
    with pytest.raises(DuplicateNoteError):
        vault.demote_note(note_id_or_path="20260526143012")


def test_create_canvas_writes_json_to_maps(vault: SlipboxVault) -> None:
    # Arrange
    payload = CreateCanvasInput(
        title="Fluxo de Decisao",
        nodes=[
            {
                "id": "n1",
                "type": "text",
                "text": "Inicio",
                "x": 0,
                "y": 0,
                "width": 100,
                "height": 100,
            },
            {
                "id": "n2",
                "type": "text",
                "text": "Fim",
                "x": 200,
                "y": 0,
                "width": 100,
                "height": 100,
            },
        ],
        edges=[
            {
                "id": "e1",
                "fromNode": "n1",
                "fromSide": "right",
                "toNode": "n2",
                "toSide": "left",
            },
        ],
    )

    # Act
    doc, rel_path = vault.create_canvas(payload=payload)

    # Assert
    assert rel_path.startswith("maps/")
    assert rel_path.endswith(".canvas")
    assert len(doc.nodes) == 2
    assert len(doc.edges) == 1

    canvas_file = vault.config.root_path / rel_path
    assert canvas_file.exists()


def test_vault_sqlite_database_synchronization_and_relative_paths(
    vault: SlipboxVault,
) -> None:
    # Arrange & Act
    vault.sync_index(force=True)
    db = vault.database

    # Assert database file exists in vault/vault.db
    assert db.db_path.exists()
    assert db.db_path.name == "vault.db"
    assert db.db_path.parent.name == "vault"

    with db.transaction() as conn:
        rows = conn.execute("SELECT * FROM notes;").fetchall()
        assert len(rows) == 4

        for row in rows:
            rel_p = row["relative_path"]
            # Strict invariant: never store absolute paths in database
            assert not Path(rel_p).is_absolute()
            assert not rel_p.startswith("/")
            assert row["folder"] in ("inbox", "notes")
            assert row["file_mtime_ns"] > 0


def test_list_all_tags_and_vault_stats_calculate_correct_aggregates(
    vault: SlipboxVault,
) -> None:
    # Arrange & Act
    tags = vault.list_all_tags()
    stats = vault.get_stats()

    # Assert
    tag_names = {t.tag for t in tags}
    assert "direito-administrativo" in tag_names
    assert "distributed-systems" in tag_names

    assert stats.total_notes == 4
    assert stats.languages.get("pt") == 3
    assert stats.languages.get("en") == 1
    assert stats.orphan_count == 1


def test_vault_cache_hit_on_unmodified_files(vault: SlipboxVault) -> None:
    # First load populates the cache
    notes_first = vault.load_all_notes()
    assert len(notes_first) == 4

    # Second load should return the exact same cached NoteDocument instances
    notes_second = vault.load_all_notes()
    assert len(notes_second) == 4

    first_map = {n.id: n for n in notes_first}
    second_map = {n.id: n for n in notes_second}
    for note_id, note_doc in first_map.items():
        assert note_doc is second_map[note_id]


def test_vault_cache_invalidates_on_file_modification(vault: SlipboxVault) -> None:
    # Warm up cache
    vault.load_all_notes()
    target_file = vault.config.notes_path / "20260530121554.estado.md"

    # Modify file directly on disk
    old_content = target_file.read_text(encoding="utf-8")
    new_content = old_content.replace(
        "Conceito e Elementos Fundamentais",
        "Conceito e Soberania Atualizada",
    )
    target_file.write_text(new_content, encoding="utf-8")

    # Reloading notes should pick up the modification
    notes_updated = vault.load_all_notes()
    estado_note = next(n for n in notes_updated if n.id == "20260530121554")
    assert estado_note.h1_subtitle == "Conceito e Soberania Atualizada"


def test_vault_cache_evicts_deleted_files(vault: SlipboxVault) -> None:
    # Warm up cache
    notes_before = vault.load_all_notes()
    assert len(notes_before) == 4

    # Delete one file directly on disk
    orphan_file = vault.config.inbox_path / "20260601090000.nota-isolada.md"
    assert orphan_file.exists()
    orphan_file.unlink()

    # Next load should reflect deletion in cache and stats
    notes_after = vault.load_all_notes()
    assert len(notes_after) == 3
    assert vault.get_note("20260601090000") is None
    assert vault.get_stats().total_notes == 3


def test_link_and_unlink_notes_reject_all_and_invalid_block_types(
    vault: SlipboxVault,
) -> None:
    # link_notes with block_type="all"
    with pytest.raises(ValueError, match="Invalid block_type 'all'"):
        vault.link_notes(
            LinkNotesInput(
                source_id_or_path="20260530121554",
                target_slug_or_id="target-id",
                description="desc",
                block_type="all",
            )
        )

    # unlink_notes with block_type="all"
    with pytest.raises(ValueError, match="Invalid block_type 'all'"):
        vault.unlink_notes(
            UnlinkNotesInput(
                source_id_or_path="20260530121554",
                target_slug_or_id="target-id",
                block_type="all",
            )
        )

    # link_notes with invalid block_type="custom"
    with pytest.raises(ValueError, match="Invalid block_type 'custom'"):
        vault.link_notes(
            LinkNotesInput(
                source_id_or_path="20260530121554",
                target_slug_or_id="target-id",
                description="desc",
                block_type="custom",
            )
        )


def test_slipbox_vault_rejects_none_config() -> None:
    # Arrange & Act & Assert
    with pytest.raises(TypeError, match="cannot be None"):
        SlipboxVault(config=None)  # type: ignore[arg-type]
