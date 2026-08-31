"""
Tests for SlipboxVault repository operations.
"""

import pytest

from slipbox_mcp.models import (
    CreateNoteInput,
    NoteFolder,
    UpdateNoteInput,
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
        folder="inbox",
        lang="pt",
        tags=["direito-constitucional", "jurisdicao"],
        alias=["Controle Constitucional"],
        link_block=["[[20260530121554.estado]]"],
        glossary_block=["[[Supremacia Constitucional]]: norma superior"],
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


def test_create_note_existing_filename_without_overwrite_raises_error(
    vault: SlipboxVault,
) -> None:
    # Arrange
    payload = CreateNoteInput(
        id="20260530121554",
        title="Estado",
        body="Tentativa de sobrescrita.",
        folder="notes",
        overwrite=False,
    )

    # Act & Assert
    with pytest.raises(FileExistsError):
        vault.create_note(payload=payload)


def test_update_note_appends_body_and_new_tags_without_overwriting_structure(
    vault: SlipboxVault,
) -> None:
    # Arrange
    payload = UpdateNoteInput(
        note_id_or_path="20260530121554",
        append_body="Adicionando novo paragrafo de analise.",
        append_tags=["novo-tag-adicionado"],
        append_links=["[[Novo Link]]: explicacao do link"],
    )

    # Act
    updated = vault.update_note(payload=payload)

    # Assert
    assert "Adicionando novo paragrafo de analise." in updated.body
    assert "novo-tag-adicionado" in updated.frontmatter.tags
    assert "direito-administrativo" in updated.frontmatter.tags
    assert "Novo Link" in updated.wikilinks


def test_promote_note_moves_file_from_inbox_to_notes(vault: SlipboxVault) -> None:
    # Arrange
    inbox_file = vault.config.inbox_path / "20260530121138.aparato-estatal.md"
    assert inbox_file.exists()

    # Act
    promoted = vault.promote_note(note_id_or_path="20260530121138", overwrite=True)

    # Assert
    assert promoted.folder == "notes"
    assert not inbox_file.exists()
    dest_file = vault.config.notes_path / "20260530121138.aparato-estatal.md"
    assert dest_file.exists()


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
    for note_id in first_map:
        assert first_map[note_id] is second_map[note_id]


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

