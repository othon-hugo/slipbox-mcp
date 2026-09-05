"""Strict domain enumerations for Slipbox MCP."""

from __future__ import annotations

from enum import Enum


class VaultFolder(str, Enum):
    """Physical directory partitions within the vault."""

    INBOX = "inbox"
    NOTES = "notes"
    ARCHIVE = "archive"
    MAPS = "maps"


class FolderScope(str, Enum):
    """Search and audit folder scope filters."""

    ALL = "all"
    INBOX = "inbox"
    NOTES = "notes"
    ARCHIVE = "archive"


class SupportedLanguage(str, Enum):
    """Supported ISO 639-1 language codes for notes."""

    PT = "pt"
    EN = "en"
    ES = "es"
    FR = "fr"
    DE = "de"
    IT = "it"


class FrontmatterField(str, Enum):
    """Standard fields supported in note YAML frontmatter."""

    ID = "id"
    TITLE = "title"
    ABSTRACT = "abstract"
    DATE = "date"
    LANGUAGE = "language"
    TAGS = "tags"
    ALIAS = "alias"


class BackmatterBlock(str, Enum):
    """Delimited backmatter blocks parsed from notes."""

    LINK_BLOCK = "link-block"
    GLOSSARY_BLOCK = "glossary-block"


class AuditBlockTarget(str, Enum):
    """Target backmatter block for scoped audits."""

    ALL = "all"
    LINK_BLOCK = "link-block"
    GLOSSARY_BLOCK = "glossary-block"


class TagUpdateMode(str, Enum):
    """Mutation strategy for granular tag updates."""

    REPLACE = "replace"
    ADD = "add"
    REMOVE = "remove"


class AliasUpdateMode(str, Enum):
    """Mutation strategy for granular alias updates."""

    REPLACE = "replace"
    ADD = "add"
    REMOVE = "remove"
