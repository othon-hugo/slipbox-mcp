"""
Unit tests for VaultDatabase.
Validates SQLite schema creation, WAL journal mode, relative path enforcement,
transactional rollback, cascades, and statistical queries.
"""

from pathlib import Path

import pytest

from slipbox_mcp.database import CURRENT_SCHEMA_VERSION, VaultDatabase
from slipbox_mcp.models import NoteDocument, NoteFrontmatter


@pytest.fixture
def temp_vault_root(tmp_path: Path) -> Path:
    vault = tmp_path / "test_vault"
    vault.mkdir()
    (vault / "inbox").mkdir()
    (vault / "notes").mkdir()
    (vault / "maps").mkdir()
    return vault


@pytest.fixture
def vault_db(temp_vault_root: Path) -> VaultDatabase:
    db_path = temp_vault_root / "vault" / "vault.db"
    return VaultDatabase(db_path=db_path, vault_root=temp_vault_root)


def test_vault_database_initialization_creates_db_and_wal_mode(
    vault_db: VaultDatabase,
) -> None:
    # Arrange & Act
    db_file = vault_db.db_path

    # Assert
    assert db_file.exists()
    with vault_db.transaction() as conn:
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        foreign_keys = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        version = conn.execute("SELECT version FROM schema_migrations ORDER BY version DESC LIMIT 1;").fetchone()[0]

        assert journal_mode.lower() == "wal"
        assert foreign_keys == 1
        assert version == CURRENT_SCHEMA_VERSION


def test_upsert_note_enforces_relative_path_and_stores_relations(
    vault_db: VaultDatabase,
    temp_vault_root: Path,
) -> None:
    # Arrange
    note_path = temp_vault_root / "inbox" / "20260530120000.teste.md"
    note_path.write_text("dummy", encoding="utf-8")

    doc = NoteDocument(
        id="20260530120000",
        slug="teste",
        folder="inbox",
        relative_path="inbox/20260530120000.teste.md",
        absolute_path=str(note_path),
        frontmatter=NoteFrontmatter(
            id="20260530120000",
            title="Teste de Nota",
            date="2026-05-30 12:00:00",
            language="pt",
            tags=["tag-a", "tag-b"],
            alias=["Alias Teste"],
        ),
        raw_content="dummy",
        h1_title="Teste de Nota",
        h1_subtitle="Subtitulo de Teste",
        body="Corpo de teste para demonstrar armazenamento.",
        link_block_raw="- [[20260530110000.origem]]: conexao essencial\n- [[Conceito Placeholder]]: relacao futura",
        glossary_block_raw="- [[Termo]]: definicao objetiva",
        wikilinks=["[[20260530110000.origem]]", "[[Inline Concept]]"],
        char_count=45,
        is_valid_zettelkasten=True,
    )

    # Act
    vault_db.upsert_note(doc=doc, mtime_ns=123456789)

    # Assert
    with vault_db.transaction() as conn:
        note_row = conn.execute("SELECT * FROM notes WHERE id = ?;", (doc.id,)).fetchone()
        assert note_row is not None
        assert note_row["title"] == "Teste de Nota"
        assert note_row["folder"] == "inbox"
        assert note_row["file_mtime_ns"] == 123456789
        assert not Path(note_row["relative_path"]).is_absolute()
        assert note_row["relative_path"] == "inbox/20260530120000.teste.md"

        # Check tags
        tag_rows = conn.execute("SELECT tag FROM note_tags WHERE note_id = ? ORDER BY tag;", (doc.id,)).fetchall()
        assert [r["tag"] for r in tag_rows] == ["tag-a", "tag-b"]

        # Check aliases
        alias_rows = conn.execute("SELECT alias FROM note_aliases WHERE note_id = ?;", (doc.id,)).fetchall()
        assert [r["alias"] for r in alias_rows] == ["Alias Teste"]

        # Check links
        link_rows = conn.execute("SELECT target_ref, block_type, description FROM note_links WHERE source_id = ?;", (doc.id,)).fetchall()
        assert len(link_rows) >= 3


def test_upsert_note_rejects_absolute_path_outside_vault(
    vault_db: VaultDatabase,
    tmp_path: Path,
) -> None:
    # Arrange
    outside_file = tmp_path / "outside.md"
    outside_file.write_text("forbidden", encoding="utf-8")

    doc = NoteDocument(
        id="20260530120001",
        slug="outside",
        folder="inbox",
        relative_path=str(outside_file.resolve()),
        absolute_path=str(outside_file.resolve()),
        frontmatter=NoteFrontmatter(
            id="20260530120001",
            title="Outside Note",
            date="2026-05-30 12:00:01",
            language="pt",
        ),
        raw_content="forbidden",
        h1_title="Outside Note",
    )

    # Act & Assert
    with pytest.raises(ValueError, match="outside the vault root"):
        vault_db.upsert_note(doc=doc, mtime_ns=100)


def test_delete_note_cascades_to_relations(
    vault_db: VaultDatabase,
    temp_vault_root: Path,
) -> None:
    # Arrange
    note_path = temp_vault_root / "inbox" / "20260530120002.casc.md"
    note_path.write_text("content", encoding="utf-8")

    doc = NoteDocument(
        id="20260530120002",
        slug="casc",
        folder="inbox",
        relative_path="inbox/20260530120002.casc.md",
        absolute_path=str(note_path),
        frontmatter=NoteFrontmatter(
            id="20260530120002",
            title="Cascading Note",
            date="2026-05-30 12:00:02",
            language="pt",
            tags=["cascade-tag"],
            alias=["Cascade Alias"],
        ),
        raw_content="content",
        h1_title="Cascading Note",
        link_block_raw="- [[Target]]: relation",
    )
    vault_db.upsert_note(doc=doc, mtime_ns=100)

    # Act
    vault_db.delete_note(note_id="20260530120002")

    # Assert
    with vault_db.transaction() as conn:
        assert conn.execute("SELECT COUNT(*) FROM notes WHERE id = '20260530120002';").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM note_tags WHERE note_id = '20260530120002';").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM note_aliases WHERE note_id = '20260530120002';").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM note_links WHERE source_id = '20260530120002';").fetchone()[0] == 0


def test_upsert_canvas_stores_canvas_and_relative_node_references(
    vault_db: VaultDatabase,
    temp_vault_root: Path,
) -> None:
    # Arrange
    canvas_file = temp_vault_root / "maps" / "20260530120003.mapa.canvas"
    canvas_file.write_text("{}", encoding="utf-8")

    nodes = [
        {
            "id": "n1",
            "type": "file",
            "file": "notes/target.md",
            "x": 0,
            "y": 0,
            "width": 200,
            "height": 100,
        },
        {
            "id": "n2",
            "type": "text",
            "text": "sample text",
            "x": 300,
            "y": 0,
            "width": 200,
            "height": 100,
        },
    ]
    edges = [{"id": "e1", "fromNode": "n1", "toNode": "n2"}]

    # Act
    vault_db.upsert_canvas(
        canvas_id="20260530120003",
        slug="mapa",
        title="Mapa Conceitual",
        relative_path="maps/20260530120003.mapa.canvas",
        mtime_ns=500,
        nodes=nodes,
        edges=edges,
    )

    # Assert
    with vault_db.transaction() as conn:
        canvas_row = conn.execute("SELECT * FROM canvases WHERE id = '20260530120003';").fetchone()
        assert canvas_row is not None
        assert canvas_row["node_count"] == 2
        assert canvas_row["edge_count"] == 1
        assert not Path(canvas_row["relative_path"]).is_absolute()

        nodes_rows = conn.execute("SELECT * FROM canvas_nodes WHERE canvas_id = '20260530120003';").fetchall()
        assert len(nodes_rows) == 2
        node_file = next(n for n in nodes_rows if n["node_id"] == "n1")
        assert node_file["file_ref"] == "notes/target.md"


def test_get_vault_stats_computes_accurate_aggregations(
    vault_db: VaultDatabase,
    temp_vault_root: Path,
) -> None:
    # Arrange: Note 1 with link to Note 2
    doc1 = NoteDocument(
        id="20260530120010",
        slug="n1",
        folder="inbox",
        relative_path="inbox/20260530120010.n1.md",
        absolute_path=str(temp_vault_root / "inbox/20260530120010.n1.md"),
        frontmatter=NoteFrontmatter(
            id="20260530120010",
            title="Note 1",
            date="2026-05-30 12:00:10",
            language="pt",
            tags=["law"],
        ),
        raw_content="text",
        h1_title="Note 1",
        char_count=100,
        link_block_raw="- [[20260530120011.n2]]: conexao",
    )

    # Note 2 in notes folder
    doc2 = NoteDocument(
        id="20260530120011",
        slug="n2",
        folder="notes",
        relative_path="notes/20260530120011.n2.md",
        absolute_path=str(temp_vault_root / "notes/20260530120011.n2.md"),
        frontmatter=NoteFrontmatter(
            id="20260530120011",
            title="Note 2",
            date="2026-05-30 12:00:11",
            language="en",
            tags=["law", "tech"],
        ),
        raw_content="text2",
        h1_title="Note 2",
        char_count=200,
    )

    # Note 3 is orphan (no links)
    doc3 = NoteDocument(
        id="20260530120012",
        slug="n3",
        folder="notes",
        relative_path="notes/20260530120012.n3.md",
        absolute_path=str(temp_vault_root / "notes/20260530120012.n3.md"),
        frontmatter=NoteFrontmatter(
            id="20260530120012",
            title="Note 3",
            date="2026-05-30 12:00:12",
            language="pt",
        ),
        raw_content="orphan text",
        h1_title="Note 3",
        char_count=300,
    )

    vault_db.upsert_note(doc=doc1, mtime_ns=1)
    vault_db.upsert_note(doc=doc2, mtime_ns=2)
    vault_db.upsert_note(doc=doc3, mtime_ns=3)

    # Act
    stats = vault_db.get_vault_stats()

    # Assert
    assert stats["total_notes"] == 3
    assert stats["inbox_notes"] == 1
    assert stats["permanent_notes"] == 2
    assert stats["unique_tags_count"] == 2  # law, tech
    assert stats["orphan_notes_count"] == 1  # Note 3 is orphan
    assert stats["average_character_count"] == 200.0
    assert stats["languages"]["pt"] == 2
    assert stats["languages"]["en"] == 1
