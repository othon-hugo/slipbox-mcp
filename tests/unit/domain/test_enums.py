"""Unit tests for domain enumerations."""

from __future__ import annotations

from slipbox.domain.enums import (
    AliasUpdateMode,
    AuditBlockTarget,
    BackmatterBlock,
    FolderScope,
    FrontmatterField,
    SupportedLanguage,
    TagUpdateMode,
    VaultFolder,
)


def test_vault_folder_members() -> None:
    # Arrange & Act & Assert
    assert VaultFolder.INBOX.value == "inbox"
    assert VaultFolder.NOTES.value == "notes"
    assert VaultFolder.ARCHIVE.value == "archive"
    assert VaultFolder.MAPS.value == "maps"


def test_folder_scope_members() -> None:
    # Arrange & Act & Assert
    assert FolderScope.ALL.value == "all"
    assert FolderScope.INBOX.value == "inbox"
    assert FolderScope.NOTES.value == "notes"
    assert FolderScope.ARCHIVE.value == "archive"


def test_supported_languages() -> None:
    # Arrange & Act & Assert
    assert SupportedLanguage.PT.value == "pt"
    assert SupportedLanguage.EN.value == "en"
    assert SupportedLanguage.ES.value == "es"
    assert SupportedLanguage.FR.value == "fr"
    assert SupportedLanguage.DE.value == "de"
    assert SupportedLanguage.IT.value == "it"


def test_frontmatter_fields() -> None:
    # Arrange & Act & Assert
    assert FrontmatterField.ID.value == "id"
    assert FrontmatterField.TITLE.value == "title"
    assert FrontmatterField.ABSTRACT.value == "abstract"
    assert FrontmatterField.DATE.value == "date"
    assert FrontmatterField.LANGUAGE.value == "language"
    assert FrontmatterField.TAGS.value == "tags"
    assert FrontmatterField.ALIAS.value == "alias"


def test_backmatter_blocks() -> None:
    # Arrange & Act & Assert
    assert BackmatterBlock.LINK_BLOCK.value == "link-block"
    assert BackmatterBlock.GLOSSARY_BLOCK.value == "glossary-block"


def test_audit_block_targets() -> None:
    # Arrange & Act & Assert
    assert AuditBlockTarget.ALL.value == "all"
    assert AuditBlockTarget.LINK_BLOCK.value == "link-block"
    assert AuditBlockTarget.GLOSSARY_BLOCK.value == "glossary-block"


def test_tag_update_modes() -> None:
    # Arrange & Act & Assert
    assert TagUpdateMode.REPLACE.value == "replace"
    assert TagUpdateMode.ADD.value == "add"
    assert TagUpdateMode.REMOVE.value == "remove"


def test_alias_update_modes() -> None:
    # Arrange & Act & Assert
    assert AliasUpdateMode.REPLACE.value == "replace"
    assert AliasUpdateMode.ADD.value == "add"
    assert AliasUpdateMode.REMOVE.value == "remove"
