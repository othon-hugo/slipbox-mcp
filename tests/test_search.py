"""
Tests for SlipboxSearchEngine granular query filters and graph traversal.
"""

import pytest

from slipbox_mcp.exceptions import InvalidQueryError
from slipbox_mcp.models import (
    SearchBlockTarget,
    SearchFilter,
    TagMatchMode,
)
from slipbox_mcp.search import SlipboxSearchEngine
from slipbox_mcp.vault import SlipboxVault


def test_search_by_query_text_finds_matching_notes_and_extracts_snippets(
    vault: SlipboxVault,
) -> None:
    # Arrange
    engine = SlipboxSearchEngine(vault=vault)
    query_filter = SearchFilter(query="soberania")

    # Act
    results = engine.search(filter_params=query_filter)

    # Assert
    assert results.total >= 1
    found_ids = [r.id for r in results.results]
    assert "20260530121554" in found_ids
    matched_result = next(r for r in results.results if r.id == "20260530121554")
    assert len(matched_result.snippets) > 0
    assert any("soberania" in s.text.lower() for s in matched_result.snippets)


def test_search_by_regex_matches_patterns(vault: SlipboxVault) -> None:
    # Arrange
    engine = SlipboxSearchEngine(vault=vault)
    regex_filter = SearchFilter(
        query=r"pessoa\s+juridica",
        is_regex=True,
    )

    # Act
    results = engine.search(filter_params=regex_filter)

    # Assert
    assert results.total >= 1
    found_ids = [r.id for r in results.results]
    assert "20260530121554" in found_ids


def test_search_with_tag_filters_any_and_all_modes(vault: SlipboxVault) -> None:
    # Arrange
    engine = SlipboxSearchEngine(vault=vault)

    filter_any = SearchFilter(
        tags=["direito-administrativo", "concurrency"],
        tag_match_mode=TagMatchMode.ANY,
    )
    filter_all = SearchFilter(
        tags=["direito-administrativo", "organizacao"],
        tag_match_mode=TagMatchMode.ALL,
    )

    # Act
    results_any = engine.search(filter_params=filter_any)
    results_all = engine.search(filter_params=filter_all)

    # Assert
    assert results_any.total == 3  # Estado, Aparato Estatal, Distributed Locking
    assert results_all.total == 1  # Only Aparato Estatal has both tags
    assert results_all.results[0].id == "20260530121138"


def test_search_by_language_filters_strictly(vault: SlipboxVault) -> None:
    # Arrange
    engine = SlipboxSearchEngine(vault=vault)
    filter_en = SearchFilter(language="en")
    filter_pt = SearchFilter(language="pt")

    # Act
    results_en = engine.search(filter_params=filter_en)
    results_pt = engine.search(filter_params=filter_pt)

    # Assert
    assert results_en.total == 1
    assert results_en.results[0].id == "20260526143012"
    assert results_pt.total == 3


def test_search_by_block_target_filters_body_or_blocks(vault: SlipboxVault) -> None:
    # Arrange
    engine = SlipboxSearchEngine(vault=vault)

    # "Soberania" is in the glossary block of Estado
    filter_glossary = SearchFilter(
        query="Soberania",
        block_target=SearchBlockTarget.GLOSSARY_BLOCK_ONLY,
    )
    # "soberania" is in body of Estado, so searching body with term only in glossary of another shouldn't match body
    filter_body_only = SearchFilter(
        query="Mutual Exclusion",
        block_target=SearchBlockTarget.BODY_ONLY,
    )

    # Act
    results_glossary = engine.search(filter_params=filter_glossary)
    results_body = engine.search(filter_params=filter_body_only)

    # Assert
    assert results_glossary.total >= 1
    assert results_body.total == 0  # "Mutual Exclusion" is in glossary-block, not body


def test_search_by_links_to_backlinks_finds_referencing_notes(
    vault: SlipboxVault,
) -> None:
    # Arrange
    engine = SlipboxSearchEngine(vault=vault)
    backlink_filter = SearchFilter(links_to="20260530121554.estado")

    # Act
    results = engine.search(filter_params=backlink_filter)

    # Assert
    assert results.total == 1
    assert results.results[0].id == "20260530121138"  # Aparato Estatal links to Estado


def test_search_by_orphans_only_finds_unconnected_notes(vault: SlipboxVault) -> None:
    # Arrange
    engine = SlipboxSearchEngine(vault=vault)
    orphan_filter = SearchFilter(orphans_only=True)

    # Act
    results = engine.search(filter_params=orphan_filter)

    # Assert
    assert results.total == 1
    assert results.results[0].id == "20260601090000"


def test_search_engine_rejects_none_vault() -> None:
    # Arrange & Act & Assert
    with pytest.raises(TypeError, match="cannot be None"):
        SlipboxSearchEngine(vault=None)  # type: ignore[arg-type]


def test_search_with_invalid_regex_raises_actionable_error(
    vault: SlipboxVault,
) -> None:
    # Arrange
    engine = SlipboxSearchEngine(vault=vault)
    filter_params = SearchFilter(query="[invalid-pattern", is_regex=True)

    # Act & Assert
    with pytest.raises(InvalidQueryError) as exc_info:
        engine.search(filter_params=filter_params)

    assert "[invalid-pattern" in str(exc_info.value)
    assert exc_info.value.hint is not None

