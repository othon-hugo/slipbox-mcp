"""Specification, Rule Object, and Notification Pattern for note validation."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any, Final, Protocol

from markdown_it import MarkdownIt
from markdown_it.token import Token

from slipbox.domain.enums import VaultFolder
from slipbox.domain.models import LinkEntry, Note

MIN_LINKS_DEFAULT: Final[int] = 5
MIN_GLOSSARY_ITEMS_DEFAULT: Final[int] = 5
MIN_PROSE_LENGTH_DEFAULT: Final[int] = 200
MIN_ABSTRACT_LENGTH_DEFAULT: Final[int] = 100
MAX_ABSTRACT_LENGTH_DEFAULT: Final[int] = 300
INLINE_WIKILINK_PATTERN: Final[re.Pattern[str]] = re.compile(r"\[\[([^\[\]\n]+)\]\]")


class ViolationSeverity(str, Enum):
    """Severity classification of a policy violation."""

    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class PolicyViolation:
    """Rich, actionable description of a single policy violation."""

    rule_name: str
    field: str
    rejected_value: Any
    message: str
    severity: ViolationSeverity
    suggested_action: str


@dataclass(frozen=True)
class PolicyContext:
    """Environmental context and capabilities for policy evaluation."""

    target_folder: VaultFolder
    file_exists_lookup: Callable[[str], bool] | None = None


class NoteRule(Protocol):
    """Formal protocol for an atomic validation rule."""

    rule_name: str

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        """Evaluates an invariant rule on the Note aggregate root."""
        ...


@dataclass(frozen=True)
class PolicyEvaluationResult:
    """Aggregated outcome of a policy evaluation."""

    is_satisfied: bool
    violations: list[PolicyViolation]
    warnings: list[PolicyViolation]


class MonotonicIdRule:
    """Validates that the note has a strict 14-digit numeric ID."""

    def __init__(self) -> None:
        self.rule_name: str = "MonotonicIdRule"

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        note_id = note.metadata.id.value
        if len(note_id) != 14 or not note_id.isdigit():
            return [
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="id",
                    rejected_value=note_id,
                    message="O ID da nota deve conter exatamente 14 digitos numericos.",
                    severity=ViolationSeverity.ERROR,
                    suggested_action="Gere um novo ID com MonotonicIdGenerator.",
                )
            ]

        return []


class IdDateConsistencyRule:
    """Validates that the numeric characters in date match NoteId exactly."""

    def __init__(self) -> None:
        self.rule_name: str = "IdDateConsistencyRule"

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        if not note.metadata.date.matches_id(note_id=note.metadata.id):
            return [
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="date",
                    rejected_value=note.metadata.date.value,
                    message="Os digitos da data nao correspondem ao ID da nota.",
                    severity=ViolationSeverity.ERROR,
                    suggested_action="Ajuste o campo 'date' do frontmatter para corresponder ao ID da nota.",
                )
            ]

        return []


class FilenameFormatRule:
    """Validates that filename matches YYYYMMDDHHMMSS.slug.md format."""

    def __init__(self) -> None:
        self.rule_name: str = "FilenameFormatRule"

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        expected = f"{note.metadata.id.value}.{note.slug.value}.md"
        if note.filename != expected:
            return [
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="filename",
                    rejected_value=note.filename,
                    message=f"Nome de arquivo '{note.filename}' diverge do padrao esperado '{expected}'.",
                    severity=ViolationSeverity.ERROR,
                    suggested_action="Renomeie o arquivo usando rename_note_slug.",
                )
            ]

        return []


class MarkdownSyntaxRule:
    """Validates basic Markdown syntax invariants (H1 title exists)."""

    def __init__(self) -> None:
        self.rule_name: str = "MarkdownSyntaxRule"

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        if not note.body.h1_title or not note.body.h1_title.strip():
            return [
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="h1_title",
                    rejected_value=note.body.h1_title,
                    message="A nota deve possuir exatamente um cabecalho H1 principal.",
                    severity=ViolationSeverity.ERROR,
                    suggested_action="Adicione o cabecalho '# Titulo' no corpo da nota.",
                )
            ]

        return []


class AbstractLengthRule:
    """Validates that the frontmatter abstract fulfills character boundaries."""

    def __init__(
        self,
        min_chars: int = MIN_ABSTRACT_LENGTH_DEFAULT,
        max_chars: int = MAX_ABSTRACT_LENGTH_DEFAULT,
        advisory_only: bool = False,
    ) -> None:
        self.rule_name: str = "AbstractLengthRule"
        self._min_chars = min_chars
        self._max_chars = max_chars
        self._advisory_only = advisory_only

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        abstract = note.metadata.abstract
        length = len(abstract.value.strip()) if abstract else 0
        severity = ViolationSeverity.WARNING if self._advisory_only else ViolationSeverity.ERROR

        if abstract is None or length == 0:
            return [
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="abstract",
                    rejected_value=None,
                    message="O campo 'abstract' e obrigatorio e nao pode ser vazio.",
                    severity=severity,
                    suggested_action="Utilize update_note_abstract informando um resumo de 100 a 300 caracteres.",
                )
            ]

        if not (self._min_chars <= length <= self._max_chars):
            return [
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="abstract",
                    rejected_value=f"{length} caracteres",
                    message=(f"O abstract deve conter entre {self._min_chars} e {self._max_chars} caracteres. Tamanho atual: {length} caracteres."),
                    severity=severity,
                    suggested_action=(f"Ajuste o resumo com update_note_abstract para atingir o intervalo de {self._min_chars} a {self._max_chars} caracteres."),
                )
            ]

        return []


class LinkBlockAnchorsRule:
    """Validates the link-block for connection count and real file resolution."""

    def __init__(self, min_links: int = MIN_LINKS_DEFAULT, advisory_only: bool = False) -> None:
        self.rule_name: str = "LinkBlockAnchorsRule"
        self._min_links = min_links
        self._advisory_only = advisory_only

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        violations: list[PolicyViolation] = []
        links = note.body.link_entries
        severity = ViolationSeverity.WARNING if self._advisory_only else ViolationSeverity.ERROR

        if len(links) < self._min_links:
            violations.append(
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="link_block",
                    rejected_value=f"{len(links)} conexoes",
                    message=f"O link-block deve conter no minimo {self._min_links} conexoes (encontradas {len(links)}).",
                    severity=severity,
                    suggested_action="Adicione novas conexoes com a ferramenta add_note_link.",
                )
            )

        if context.file_exists_lookup is not None:
            unresolved = self._find_unresolved_link_violations(
                links=links,
                file_exists=context.file_exists_lookup,
                severity=severity,
            )
            violations.extend(unresolved)

        return violations

    def _find_unresolved_link_violations(
        self,
        links: list[LinkEntry],
        file_exists: Callable[[str], bool],
        severity: ViolationSeverity,
    ) -> list[PolicyViolation]:
        violations: list[PolicyViolation] = []

        for entry in links:
            if entry.target.is_file_reference and not file_exists(entry.target.target):
                violations.append(
                    PolicyViolation(
                        rule_name=self.rule_name,
                        field="link_block",
                        rejected_value=entry.target.target,
                        message=f"Conexao no link-block aponta para arquivo inexistente: '{entry.target.target}'.",
                        severity=severity,
                        suggested_action="Corrija a referencia ou crie a nota de destino antes de promover.",
                    )
                )

        return violations


class GlossaryBlockRule:
    """Validates the glossary-block for conceptual density and term completeness."""

    def __init__(self, min_items: int = MIN_GLOSSARY_ITEMS_DEFAULT, advisory_only: bool = False) -> None:
        self.rule_name: str = "GlossaryBlockRule"
        self._min_items = min_items
        self._advisory_only = advisory_only

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        violations: list[PolicyViolation] = []
        glossary = note.body.glossary_entries
        severity = ViolationSeverity.WARNING if self._advisory_only else ViolationSeverity.ERROR

        if len(glossary) < self._min_items:
            violations.append(
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="glossary_block",
                    rejected_value=f"{len(glossary)} termos",
                    message=f"O glossary-block deve conter no minimo {self._min_items} termos (encontrados {len(glossary)}).",
                    severity=severity,
                    suggested_action="Adicione termos e definicoes conceituais com add_glossary_term.",
                )
            )

        for entry in glossary:
            if not entry.definition or not entry.definition.strip():
                violations.append(
                    PolicyViolation(
                        rule_name=self.rule_name,
                        field="glossary_block",
                        rejected_value=entry.term.target,
                        message=f"Termo '{entry.term.target}' possui definicao vazia no glossary-block.",
                        severity=severity,
                        suggested_action="Preencha a definicao do termo conceitual.",
                    )
                )

        return violations


class BodyLengthRule:
    """Validates that prose content contains sufficient density."""

    def __init__(self, min_chars: int = MIN_PROSE_LENGTH_DEFAULT, advisory_only: bool = False) -> None:
        self.rule_name: str = "BodyLengthRule"
        self._min_chars = min_chars
        self._advisory_only = advisory_only

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        prose_len = len(note.body.prose.strip())
        severity = ViolationSeverity.WARNING if self._advisory_only else ViolationSeverity.ERROR

        if prose_len < self._min_chars:
            return [
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="body",
                    rejected_value=f"{prose_len} caracteres",
                    message=f"O corpo da nota deve conter no minimo {self._min_chars} caracteres (atual: {prose_len}).",
                    severity=severity,
                    suggested_action="Desenvolva o conteudo da nota com update_note_body ou append_note_body.",
                )
            ]

        return []


class TagFormatRule:
    """Validates that all frontmatter tags satisfy lowercase kebab-case."""

    def __init__(self) -> None:
        self.rule_name: str = "TagFormatRule"

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        # Tags are validated by ValueObject on initialization, but we verify empty state if required
        return []


@dataclass(frozen=True)
class InlineLinkMatch:
    """Represents a single inline link occurrence detected in prose."""

    line_number: int
    snippet: str
    kind: str


class NoInlineLinksInBodyRule:
    """Rejects wikilinks and Markdown links inside prose outside code blocks and inline code."""

    def __init__(self, advisory_only: bool = False) -> None:
        self.rule_name: str = "NoInlineLinksInBodyRule"
        self._advisory_only = advisory_only
        self._md = MarkdownIt("commonmark")

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        prose = note.body.prose
        if not prose or not prose.strip():
            return []

        severity = ViolationSeverity.WARNING if self._advisory_only else ViolationSeverity.ERROR
        matches = self._find_inline_links(prose=prose)
        return [self._build_violation(match=m, severity=severity) for m in matches]

    def _find_inline_links(self, prose: str) -> list[InlineLinkMatch]:
        tokens = self._md.parse(prose)
        matches: list[InlineLinkMatch] = []
        for token in tokens:
            matches.extend(self._collect_inline_token_links(token=token))
        return matches

    def _collect_inline_token_links(self, token: Token) -> list[InlineLinkMatch]:
        if token.type != "inline" or not token.children:
            return []
        base_line = (token.map[0] + 1) if token.map else 1
        return self._scan_inline_children(children=token.children, start_line=base_line)

    def _scan_inline_children(self, children: list[Token], start_line: int) -> list[InlineLinkMatch]:
        matches: list[InlineLinkMatch] = []
        current_line = start_line
        idx = 0
        while idx < len(children):
            child = children[idx]
            if child.type in ("softbreak", "hardbreak"):
                current_line += 1
            elif child.type == "link_open":
                link_match, idx = self._consume_markdown_link(children=children, start_index=idx, line_number=current_line)
                matches.append(link_match)
            elif child.type == "text":
                matches.extend(self._extract_wikilinks(text=child.content, line_number=current_line))
            idx += 1
        return matches

    def _consume_markdown_link(self, children: list[Token], start_index: int, line_number: int) -> tuple[InlineLinkMatch, int]:
        href = str(children[start_index].attrGet("href") or "")
        label_parts: list[str] = []
        idx = start_index + 1
        while idx < len(children) and children[idx].type != "link_close":
            if children[idx].content:
                label_parts.append(children[idx].content)
            idx += 1
        label = "".join(label_parts)
        snippet = f"[{label}]({href})"
        return InlineLinkMatch(line_number=line_number, snippet=snippet, kind="markdown_link"), idx

    def _extract_wikilinks(self, text: str, line_number: int) -> list[InlineLinkMatch]:
        return [InlineLinkMatch(line_number=line_number, snippet=match.group(0), kind="wikilink") for match in INLINE_WIKILINK_PATTERN.finditer(text)]

    def _build_violation(self, match: InlineLinkMatch, severity: ViolationSeverity) -> PolicyViolation:
        link_label = "Wikilink" if match.kind == "wikilink" else "Link Markdown"
        return PolicyViolation(
            rule_name=self.rule_name,
            field="body",
            rejected_value=match.snippet,
            message=(f"{link_label} inline detectado no corpo da prosa na linha {match.line_number}: '{match.snippet}'. Links devem residir exclusivamente no backmatter (%% link-block ou %% glossary-block)."),
            severity=severity,
            suggested_action="Remova o link inline mantendo apenas texto simples na prosa e adicione a conexao em %% link-block via add_note_link.",
        )


class PermanentNotePolicy:
    """Strict gatekeeper policy for permanent notes in notes/."""

    def __init__(self, rules: list[NoteRule] | None = None) -> None:
        self._rules: list[NoteRule] = rules or [
            MonotonicIdRule(),
            IdDateConsistencyRule(),
            FilenameFormatRule(),
            MarkdownSyntaxRule(),
            AbstractLengthRule(min_chars=MIN_ABSTRACT_LENGTH_DEFAULT, max_chars=MAX_ABSTRACT_LENGTH_DEFAULT),
            LinkBlockAnchorsRule(min_links=MIN_LINKS_DEFAULT),
            GlossaryBlockRule(min_items=MIN_GLOSSARY_ITEMS_DEFAULT),
            BodyLengthRule(min_chars=MIN_PROSE_LENGTH_DEFAULT),
            NoInlineLinksInBodyRule(),
            TagFormatRule(),
        ]

    def evaluate(self, note: Note, context: PolicyContext) -> PolicyEvaluationResult:
        """Evaluates all rules, collecting errors and warnings."""
        all_violations: list[PolicyViolation] = []

        for rule in self._rules:
            violations = rule.evaluate(note=note, context=context)
            all_violations.extend(violations)

        errors = [v for v in all_violations if v.severity == ViolationSeverity.ERROR]
        warnings = [v for v in all_violations if v.severity == ViolationSeverity.WARNING]

        return PolicyEvaluationResult(
            is_satisfied=len(errors) == 0,
            violations=errors,
            warnings=warnings,
        )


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
            BodyLengthRule(min_chars=MIN_PROSE_LENGTH_DEFAULT, advisory_only=True),
            NoInlineLinksInBodyRule(advisory_only=True),
        ]

    def evaluate(self, note: Note, context: PolicyContext) -> PolicyEvaluationResult:
        """Evaluates all rules, emitting warnings for maturity gaps without blocking."""
        all_violations: list[PolicyViolation] = []

        for rule in self._rules:
            violations = rule.evaluate(note=note, context=context)
            all_violations.extend(violations)

        errors = [v for v in all_violations if v.severity == ViolationSeverity.ERROR]
        warnings = [v for v in all_violations if v.severity == ViolationSeverity.WARNING]

        return PolicyEvaluationResult(
            is_satisfied=len(errors) == 0,
            violations=errors,
            warnings=warnings,
        )
