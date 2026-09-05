"""
Pytest fixtures for Slipbox MCP test suite.
Sets up isolated temporary vault directories with mock notes.
"""

from pathlib import Path

import pytest

from slipbox_mcp.config import SlipboxConfig
from slipbox_mcp.models import NoteFrontmatter
from slipbox_mcp.parser import serialize_note
from slipbox_mcp.vault import SlipboxVault

# [Fixtures]


@pytest.fixture
def temp_vault_dir(tmp_path: Path) -> Path:
    inbox = tmp_path / "inbox"
    notes = tmp_path / "notes"
    archive = tmp_path / "archive"
    maps = tmp_path / "maps"
    templates = tmp_path / "templates"
    attachments = tmp_path / "attachments"

    inbox.mkdir(parents=True)
    notes.mkdir(parents=True)
    archive.mkdir(parents=True)
    maps.mkdir(parents=True)
    templates.mkdir(parents=True)
    attachments.mkdir(parents=True)

    # Note A in notes/
    note_a_fm = NoteFrontmatter(
        id="20260530121554",
        title="Estado",
        date="2026-05-30 12:15:54",
        language="pt",
        tags=["direito-administrativo", "teoria-geral"],
        alias=["State"],
    )
    note_a_content = serialize_note(
        frontmatter=note_a_fm,
        title="Estado",
        subtitle="Conceito e Elementos Fundamentais",
        body="O Estado e a pessoa juridica de direito publico que exerce soberania sobre um territorio.",
        link_block=["[[20260530122128.governo]]: orgao que define diretrizes"],
        glossary_block=["[[Soberania]]: poder supremo do Estado"],
    )
    (notes / "20260530121554.estado.md").write_text(note_a_content, encoding="utf-8")

    # Note B in inbox/
    note_b_fm = NoteFrontmatter(
        id="20260530121138",
        title="Aparato Estatal",
        date="2026-05-30 12:11:38",
        language="pt",
        tags=["direito-administrativo", "organizacao"],
        alias=[],
    )
    note_b_content = serialize_note(
        frontmatter=note_b_fm,
        title="Aparato Estatal",
        subtitle="Estrutura Instrumental",
        body=(
            "O Aparato Estatal e o aparelhamento tecnico e administrativo estruturado para satisfazer as necessidades "
            "essenciais e secundarias de toda a coletividade. Funciona sob diretrizes governamentais estritas, operando "
            "como instrumento de concretizacao das politicas publicas e servicos essenciais do Estado de Direito."
        ),
        link_block=[
            "[[20260530121554.estado]]: pessoa juridica de direito publico",
            "[[20260530122128.governo]]: cupula diretiva do poder estatal",
            "[[20260530123500.administracao-publica]]: gestao executiva",
            "[[20260530124000.servico-publico]]: prestacao a sociedade",
            "[[20260530124500.interesse-coletivo]]: finalidade publica",
        ],
        glossary_block=[
            "[[Orgaos Publicos]]: centros de competencia despersonalizados",
            "[[Agentes Publicos]]: pessoas fisicas que manifestam a vontade estatal",
            "[[Entidades Administrativas]]: pessoas juridicas da administracao indireta",
            "[[Competencia]]: limite legal do poder de agir",
            "[[Hierarquia]]: relacao de subordinacao entre orgaos",
        ],
    )
    (inbox / "20260530121138.aparato-estatal.md").write_text(note_b_content, encoding="utf-8")

    # Note C in notes/ (English language note)
    note_c_fm = NoteFrontmatter(
        id="20260526143012",
        title="Distributed Locking",
        date="2026-05-26 14:30:12",
        language="en",
        tags=["distributed-systems", "concurrency"],
        alias=["DLM"],
    )
    note_c_content = serialize_note(
        frontmatter=note_c_fm,
        title="Distributed Locking",
        subtitle="Coordination in Multi-Node Architectures",
        body="Distributed locking is a mechanism to synchronize access to shared resources across servers.",
        link_block=["[[20260526154530.cache-coherency]]: related concurrency pattern"],
        glossary_block=["[[Mutual Exclusion]]: ensuring only one node enters critical section"],
    )
    (notes / "20260526143012.distributed-locking.md").write_text(note_c_content, encoding="utf-8")

    # Note D (Orphan note)
    note_d_fm = NoteFrontmatter(
        id="20260601090000",
        title="Nota Isolada",
        date="2026-06-01 09:00:00",
        language="pt",
        tags=["rascunho"],
        alias=[],
    )
    note_d_content = serialize_note(
        frontmatter=note_d_fm,
        title="Nota Isolada",
        subtitle="Sem Conexoes",
        body="Esta nota nao possui links de entrada nem de saida.",
        link_block=[],
        glossary_block=[],
    )
    (inbox / "20260601090000.nota-isolada.md").write_text(note_d_content, encoding="utf-8")

    return tmp_path


@pytest.fixture
def vault(temp_vault_dir: Path) -> SlipboxVault:
    """Provides a SlipboxVault instance configured with the temporary test vault."""
    config = SlipboxConfig(root_path=temp_vault_dir)
    return SlipboxVault(config=config)
