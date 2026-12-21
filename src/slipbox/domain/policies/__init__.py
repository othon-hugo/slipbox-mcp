"""Domain validation policies and atomic rules package."""

from __future__ import annotations

from slipbox.domain.policies.backmatter_rules import (
    INDENTED_DELIMITER_PATTERN,
    VAGUE_LINK_DESCRIPTIONS,
    ColumnZeroDelimitersRule,
    GlossaryBlockRule,
    LinkBlockAnchorsRule,
)
from slipbox.domain.policies.base import (
    MAX_ABSTRACT_LENGTH_DEFAULT,
    MAX_CALLOUTS_DEFAULT,
    MIN_ABSTRACT_LENGTH_DEFAULT,
    MIN_GLOSSARY_ITEMS_DEFAULT,
    MIN_LINKS_DEFAULT,
    MIN_PROSE_LENGTH_DEFAULT,
    RECOMMENDED_PROSE_LENGTH_DEFAULT,
    NoteRule,
    PolicyContext,
    PolicyEvaluationResult,
    PolicyViolation,
    ViolationSeverity,
)
from slipbox.domain.policies.composite import (
    FleetingNotePolicy,
    PermanentNotePolicy,
)
from slipbox.domain.policies.content_rules import (
    ALLOWED_CALLOUT_TYPES,
    CALLOUT_LINE_PATTERN,
    EMOJI_PATTERN,
    INLINE_WIKILINK_PATTERN,
    BodyLengthRule,
    CalloutConstraintsRule,
    InlineLinkMatch,
    MarkdownSyntaxRule,
    MermaidQuotedLabelsRule,
    NoEmojisRule,
    NoInlineLinksInBodyRule,
)
from slipbox.domain.policies.metadata_rules import (
    AbstractLengthRule,
    FilenameFormatRule,
    IdDateConsistencyRule,
    MonotonicIdRule,
    TagFormatRule,
    TitleConsistencyRule,
)

__all__ = [
    "ALLOWED_CALLOUT_TYPES",
    "CALLOUT_LINE_PATTERN",
    "EMOJI_PATTERN",
    "INDENTED_DELIMITER_PATTERN",
    "INLINE_WIKILINK_PATTERN",
    "MAX_ABSTRACT_LENGTH_DEFAULT",
    "MAX_CALLOUTS_DEFAULT",
    "MIN_ABSTRACT_LENGTH_DEFAULT",
    "MIN_GLOSSARY_ITEMS_DEFAULT",
    "MIN_LINKS_DEFAULT",
    "MIN_PROSE_LENGTH_DEFAULT",
    "RECOMMENDED_PROSE_LENGTH_DEFAULT",
    "VAGUE_LINK_DESCRIPTIONS",
    "AbstractLengthRule",
    "BodyLengthRule",
    "CalloutConstraintsRule",
    "ColumnZeroDelimitersRule",
    "FilenameFormatRule",
    "FleetingNotePolicy",
    "GlossaryBlockRule",
    "IdDateConsistencyRule",
    "InlineLinkMatch",
    "LinkBlockAnchorsRule",
    "MarkdownSyntaxRule",
    "MermaidQuotedLabelsRule",
    "MonotonicIdRule",
    "NoEmojisRule",
    "NoInlineLinksInBodyRule",
    "NoteRule",
    "PermanentNotePolicy",
    "PolicyContext",
    "PolicyEvaluationResult",
    "PolicyViolation",
    "TagFormatRule",
    "TitleConsistencyRule",
    "ViolationSeverity",
]
