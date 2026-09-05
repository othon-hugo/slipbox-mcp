"""
Tests for rename_note, archive_note, and unarchive_note operations and tools.
"""

from pathlib import Path
from typing import Any

import pytest

from slipbox_mcp.config import SlipboxConfig
from slipbox_mcp.exceptions import DuplicateNoteError, VaultValidationError
from slipbox_mcp.models import CreateCanvasInput, RenameNoteInput
from slipbox_mcp.server import create_server
from slipbox_mcp.vault import SlipboxVault


def test_archive_note_moves_file_to_archive_directory(vault: SlipboxVault) -> None:
    # Arrange: Note A is in notes/
    src_file = vault.config.notes_path / "20260530121554.estado.md"
    assert src_file.exists()

    # Act
    archived = vault.archive_note(note_id_or_path="20260530121554")

    # Assert
    assert archived.folder == "archive"
    assert not src_file.exists()
    dest_file = vault.config.archive_path / "20260530121554.estado.md"
    assert dest_file.exists()

    # Verify vault stats reflects archive
    stats = vault.get_stats()
    assert stats.archive_count == 1


def test_archive_note_raises_duplicate_if_already_in_archive(vault: SlipboxVault) -> None:
    # Pre-create duplicate in archive
    archive_file = vault.config.archive_path / "20260530121554.estado.md"
    archive_file.write_text("duplicate", encoding="utf-8")

    with pytest.raises(DuplicateNoteError):
        vault.archive_note(note_id_or_path="20260530121554")


def test_unarchive_note_to_inbox(vault: SlipboxVault) -> None:
    # First archive Note A
    vault.archive_note(note_id_or_path="20260530121554")
    archive_file = vault.config.archive_path / "20260530121554.estado.md"
    assert archive_file.exists()

    # Act: Unarchive back to inbox
    unarchived = vault.unarchive_note(note_id_or_path="20260530121554", destination="inbox")

    # Assert
    assert unarchived.folder == "inbox"
    assert not archive_file.exists()
    inbox_file = vault.config.inbox_path / "20260530121554.estado.md"
    assert inbox_file.exists()


def test_unarchive_note_to_notes_validates_permanent_integrity(vault: SlipboxVault) -> None:
    # Note D has no links/glossary. Archive it first.
    vault.archive_note(note_id_or_path="20260601090000")

    # Attempting to unarchive Note D directly to notes/ should fail validation
    with pytest.raises(VaultValidationError):
        vault.unarchive_note(note_id_or_path="20260601090000", destination="notes")


def test_rename_note_updates_title_slug_and_filename(vault: SlipboxVault) -> None:
    # Arrange: Note A is 20260530121554.estado.md
    old_file = vault.config.notes_path / "20260530121554.estado.md"
    assert old_file.exists()

    # Act
    payload = RenameNoteInput(
        note_id_or_path="20260530121554",
        new_title="Estado Democratico de Direito",
        new_slug="estado-democratico-de-direito",
        update_references=False,
    )
    renamed = vault.rename_note(payload=payload)

    # Assert
    assert renamed.id == "20260530121554"
    assert renamed.frontmatter.title == "Estado Democratico de Direito"
    assert renamed.slug == "estado-democratico-de-direito"
    assert not old_file.exists()

    new_file = vault.config.notes_path / "20260530121554.estado-democratico-de-direito.md"
    assert new_file.exists()


def test_rename_note_refactors_wikilinks_in_other_notes_and_canvases(vault: SlipboxVault) -> None:
    # Create canvas referencing 20260530121554.estado
    _, canvas_rel_path = vault.create_canvas(
        payload=CreateCanvasInput(
            title="Mapa Politico",
            nodes=[{"id": "n1", "type": "file", "file": "notes/20260530121554.estado.md", "x": 0, "y": 0, "width": 100, "height": 100}],
            edges=[],
        )
    )

    # Note B has [[20260530121554.estado]]: pessoa juridica...
    note_b_file = vault.config.inbox_path / "20260530121138.aparato-estatal.md"
    assert "20260530121554.estado" in note_b_file.read_text(encoding="utf-8")

    # Act: rename with update_references=True
    payload = RenameNoteInput(
        note_id_or_path="20260530121554",
        new_title="Estado Soberano",
        new_slug="estado-soberano",
        update_references=True,
    )
    vault.rename_note(payload=payload)

    # Assert Note B updated
    note_b_content = note_b_file.read_text(encoding="utf-8")
    assert "[[20260530121554.estado-soberano]]" in note_b_content
    assert "[[20260530121554.estado]]" not in note_b_content

    # Assert Canvas updated
    canvas_file = vault.config.root_path / canvas_rel_path
    canvas_content = canvas_file.read_text(encoding="utf-8")
    assert "20260530121554.estado-soberano" in canvas_content


@pytest.mark.asyncio
async def test_mcp_rename_archive_unarchive_tools(temp_vault_dir: Path) -> None:
    config = SlipboxConfig(root_path=temp_vault_dir)
    server = create_server(config=config)

    # 1. Archive tool
    arc_res: Any = await server.call_tool(
        name="archive_note",
        arguments={"note_id_or_path": "20260530121554"},
    )
    assert len(arc_res.content) > 0
    assert "archive/20260530121554.estado.md" in arc_res.content[0].text

    # Read archive resource
    res = await server.read_resource("slipbox://archive/20260530121554")
    assert "Estado" in str(res)

    # 2. Unarchive tool
    unarc_res: Any = await server.call_tool(
        name="unarchive_note",
        arguments={"note_id_or_path": "20260530121554", "destination": "inbox"},
    )
    assert len(unarc_res.content) > 0
    assert "inbox/20260530121554.estado.md" in unarc_res.content[0].text

    # 3. Rename tool
    rename_res: Any = await server.call_tool(
        name="rename_note",
        arguments={
            "note_id_or_path": "20260530121554",
            "new_title": "Estado Moderno",
            "new_slug": "estado-moderno",
        },
    )
    assert len(rename_res.content) > 0
    assert "estado-moderno" in rename_res.content[0].text
