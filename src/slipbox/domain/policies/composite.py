"""Composite note policies aggregating atomic rules for permanent and fleeting notes."""

from __future__ import annotations

from slipbox.domain.models import Note
from slipbox.domain.policies.backmatter_rules import (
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
from slipbox.domain.policies.content_rules import (
    BodyLengthRule,
    CalloutConstraintsRule,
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


def _evaluate_rule_list(rules: list[NoteRule], note: Note, context: PolicyContext) -> PolicyEvaluationResult:
    all_violations: list[PolicyViolation] = []
    for rule in rules:
        all_violations.extend(rule.evaluate(note=note, context=context))

    errors = [v for v in all_violations if v.severity == ViolationSeverity.ERROR]
    warnings = [v for v in all_violations if v.severity == ViolationSeverity.WARNING]
    return PolicyEvaluationResult(is_satisfied=len(errors) == 0, violations=errors, warnings=warnings)


class PermanentNotePolicy:
    """Strict gatekeeper policy for permanent notes in notes/."""

    def __init__(self, rules: list[NoteRule] | None = None) -> None:
        self._rules: list[NoteRule] = rules or [
            MonotonicIdRule(),
            IdDateConsistencyRule(),
            FilenameFormatRule(),
            MarkdownSyntaxRule(),
            TitleConsistencyRule(),
            ColumnZeroDelimitersRule(),
            AbstractLengthRule(min_chars=MIN_ABSTRACT_LENGTH_DEFAULT, max_chars=MAX_ABSTRACT_LENGTH_DEFAULT),
            LinkBlockAnchorsRule(min_links=MIN_LINKS_DEFAULT),
            GlossaryBlockRule(min_items=MIN_GLOSSARY_ITEMS_DEFAULT),
            BodyLengthRule(min_chars=MIN_PROSE_LENGTH_DEFAULT, recommended_chars=RECOMMENDED_PROSE_LENGTH_DEFAULT),
            NoInlineLinksInBodyRule(),
            NoEmojisRule(),
            MermaidQuotedLabelsRule(),
            CalloutConstraintsRule(max_callouts=MAX_CALLOUTS_DEFAULT),
            TagFormatRule(),
        ]

    def evaluate(self, note: Note, context: PolicyContext) -> PolicyEvaluationResult:
        """Evaluates all rules, collecting errors and warnings."""
        return _evaluate_rule_list(rules=self._rules, note=note, context=context)


class FleetingNotePolicy:
    """Advisory policy for fleeting notes and drafts in inbox/."""

    def __init__(self) -> None:
        self._rules: list[NoteRule] = [
            MonotonicIdRule(),
            IdDateConsistencyRule(),
            MarkdownSyntaxRule(),
            TagFormatRule(),
            AbstractLengthRule(
                min_chars=MIN_ABSTRACT_LENGTH_DEFAULT,
                max_chars=MAX_ABSTRACT_LENGTH_DEFAULT,
                advisory_only=True,
            ),
            LinkBlockAnchorsRule(min_links=MIN_LINKS_DEFAULT, advisory_only=True),
            GlossaryBlockRule(min_items=MIN_GLOSSARY_ITEMS_DEFAULT, advisory_only=True),
            BodyLengthRule(min_chars=MIN_PROSE_LENGTH_DEFAULT, recommended_chars=RECOMMENDED_PROSE_LENGTH_DEFAULT, advisory_only=True),
            NoInlineLinksInBodyRule(advisory_only=True),
            NoEmojisRule(advisory_only=True),
            MermaidQuotedLabelsRule(advisory_only=True),
            CalloutConstraintsRule(max_callouts=MAX_CALLOUTS_DEFAULT, advisory_only=True),
        ]

    def evaluate(self, note: Note, context: PolicyContext) -> PolicyEvaluationResult:
        """Evaluates all rules, emitting warnings for maturity gaps without blocking."""
        return _evaluate_rule_list(rules=self._rules, note=note, context=context)
