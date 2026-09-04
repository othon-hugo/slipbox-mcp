"""
Tests for markdown backmatter delimiter blocks manipulation.
"""

from slipbox_mcp.blocks import (
    BLOCK_GLOSSARY,
    BLOCK_LINK,
    format_link_bullet,
    insert_link_into_content,
    remove_link_from_content,
)


def test_format_link_bullet_with_and_without_description() -> None:
    # Arrange & Act & Assert
    assert format_link_bullet("concept") == "- [[concept]]"
    assert format_link_bullet("[[concept]]") == "- [[concept]]"
    assert format_link_bullet("concept", "description") == "- [[concept]]: description"
    assert format_link_bullet("[[concept]]", "description") == "- [[concept]]: description"


def test_insert_link_into_existing_block() -> None:
    # Arrange
    content = """# Note Title

Body text.

%% link-block
- [[existing-note]]
%%
"""
    new_line = "- [[new-note]]: connection description"

    # Act
    updated = insert_link_into_content(
        content=content,
        block_type=BLOCK_LINK,
        new_line=new_line,
    )

    # Assert
    assert "- [[existing-note]]" in updated
    assert "- [[new-note]]: connection description" in updated
    assert "%% link-block\n- [[existing-note]]\n- [[new-note]]: connection description\n%%" in updated


def test_insert_link_creates_block_if_missing() -> None:
    # Arrange
    content = """# Note Title

Body text only.
"""
    new_line = "- [[first-concept]]: term definition"

    # Act
    updated = insert_link_into_content(
        content=content,
        block_type=BLOCK_GLOSSARY,
        new_line=new_line,
    )

    # Assert
    assert "%% glossary-block\n- [[first-concept]]: term definition\n%%" in updated


def test_insert_link_idempotent_if_already_present() -> None:
    # Arrange
    content = """# Note Title

%% link-block
- [[existing-note]]
%%
"""
    new_line = "- [[existing-note]]"

    # Act
    updated = insert_link_into_content(
        content=content,
        block_type=BLOCK_LINK,
        new_line=new_line,
    )

    # Assert: Content must remain unchanged
    assert updated == content


def test_remove_link_from_block() -> None:
    # Arrange
    content = """# Note Title

%% link-block
- [[note-a]]
- [[note-b]]: description
- [[note-c]]
%%
"""

    # Act
    updated = remove_link_from_content(
        content=content,
        block_type=BLOCK_LINK,
        target_patterns=["note-b"],
    )

    # Assert
    assert "- [[note-a]]" in updated
    assert "- [[note-b]]" not in updated
    assert "- [[note-c]]" in updated


def test_remove_last_link_leaves_empty_block_delimiters() -> None:
    # Arrange
    content = """# Note Title

%% link-block
- [[only-note]]
%%
"""

    # Act
    updated = remove_link_from_content(
        content=content,
        block_type=BLOCK_LINK,
        target_patterns=["only-note"],
    )

    # Assert: Delimiters remain preserved for parser integrity
    assert "%% link-block\n%%" in updated
    assert "- [[only-note]]" not in updated
