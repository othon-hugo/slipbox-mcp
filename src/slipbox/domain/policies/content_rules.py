"""Prose, syntax, inline links, emojis, Mermaid, and Obsidian callout rules."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from markdown_it import MarkdownIt
from markdown_it.token import Token

from slipbox.domain.models import Note
from slipbox.domain.policies.base import (
    MAX_CALLOUTS_DEFAULT,
    MIN_PROSE_LENGTH_DEFAULT,
    RECOMMENDED_PROSE_LENGTH_DEFAULT,
    PolicyContext,
    PolicyViolation,
    ViolationSeverity,
)

ALLOWED_CALLOUT_TYPES: Final[frozenset[str]] = frozenset({"NOTE", "INFO", "WARNING", "TIP"})
INLINE_WIKILINK_PATTERN: Final[re.Pattern[str]] = re.compile(r"\[\[([^\[\]\n]+)\]\]")
EMOJI_PATTERN: Final[re.Pattern[str]] = re.compile(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\uFE0F]")
CALLOUT_LINE_PATTERN: Final[re.Pattern[str]] = re.compile(r"^\s*>\s*\[!([A-Za-z0-9_-]+)\]")
MERMAID_UNQUOTED_EDGE_PATTERN: Final[re.Pattern[str]] = re.compile(r"-->\|(?!\")([^|\n]+)\|")
MERMAID_UNQUOTED_BRACKET_PATTERN: Final[re.Pattern[str]] = re.compile(r"\b[A-Za-z0-9_]+\[(?!\"|\[)([^\]\n]+)\]")
MERMAID_UNQUOTED_BRACE_PATTERN: Final[re.Pattern[str]] = re.compile(r"\b[A-Za-z0-9_]+\{(?!\"|\{)([^\}\n]+)\}")
MERMAID_UNQUOTED_PAREN_PATTERN: Final[re.Pattern[str]] = re.compile(r"\b[A-Za-z0-9_]+\((?!\"|\()([^\)\n]+)\)")


@dataclass(frozen=True)
class InlineLinkMatch:
    """Represents a single inline link occurrence detected in prose."""

    line_number: int
    snippet: str
    kind: str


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


class BodyLengthRule:
    """Validates that prose content meets minimum blocking floor and recommended depth floor."""

    def __init__(
        self,
        min_chars: int = MIN_PROSE_LENGTH_DEFAULT,
        recommended_chars: int = RECOMMENDED_PROSE_LENGTH_DEFAULT,
        advisory_only: bool = False,
    ) -> None:
        self.rule_name: str = "BodyLengthRule"
        self._min_chars = min_chars
        self._recommended_chars = recommended_chars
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
                    suggested_action="Desenvolva o conteudo da nota com update_body ou append_body.",
                )
            ]

        if prose_len < self._recommended_chars:
            return [
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="body",
                    rejected_value=f"{prose_len} caracteres",
                    message=f"Prosa abaixo do piso de profundidade recomendado de {self._recommended_chars} caracteres (atual: {prose_len}).",
                    severity=ViolationSeverity.WARNING,
                    suggested_action="Considere aprofundar os mecanismos internos para atingir o piso de referencia de 8.000 caracteres.",
                )
            ]

        return []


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


class NoEmojisRule:
    """Rejects emojis across note metadata, prose, links, and glossary entries."""

    def __init__(self, advisory_only: bool = False) -> None:
        self.rule_name: str = "NoEmojisRule"
        self._advisory_only = advisory_only

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        severity = ViolationSeverity.WARNING if self._advisory_only else ViolationSeverity.ERROR
        fields_to_check = self._collect_text_fields(note=note)
        return [
            PolicyViolation(
                rule_name=self.rule_name,
                field=field_name,
                rejected_value=match.group(0),
                message=f"Emoji proibido detectado no campo '{field_name}'.",
                severity=severity,
                suggested_action="Remova todos os emojis da nota para manter padrao tecnico neutro.",
            )
            for field_name, text in fields_to_check
            if (match := EMOJI_PATTERN.search(text)) is not None
        ]

    def _collect_text_fields(self, note: Note) -> list[tuple[str, str]]:
        fields: list[tuple[str, str]] = [
            ("title", note.metadata.title),
            ("h1_title", note.body.h1_title),
            ("body", note.body.prose),
        ]
        if note.metadata.abstract is not None:
            fields.append(("abstract", note.metadata.abstract.value))
        if note.body.h1_subtitle:
            fields.append(("h1_subtitle", note.body.h1_subtitle))
        for entry in note.body.link_entries:
            fields.append(("link_block", entry.description))
        for g_entry in note.body.glossary_entries:
            fields.append(("glossary_block", g_entry.definition))
        return fields


class MermaidQuotedLabelsRule:
    """Validates that all Mermaid node and edge labels are enclosed in double quotes."""

    def __init__(self, advisory_only: bool = False) -> None:
        self.rule_name: str = "MermaidQuotedLabelsRule"
        self._advisory_only = advisory_only
        self._md = MarkdownIt("commonmark")

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        prose = note.body.prose
        if not prose or "mermaid" not in prose.lower():
            return []

        severity = ViolationSeverity.WARNING if self._advisory_only else ViolationSeverity.ERROR
        violations: list[PolicyViolation] = []
        for token in self._md.parse(prose):
            if token.type == "fence" and token.info.strip().lower() == "mermaid":
                base_line = (token.map[0] + 2) if token.map else 1
                violations.extend(self._inspect_mermaid_block(content=token.content, base_line=base_line, severity=severity))
        return violations

    def _inspect_mermaid_block(self, content: str, base_line: int, severity: ViolationSeverity) -> list[PolicyViolation]:
        violations: list[PolicyViolation] = []
        for offset, line in enumerate(content.splitlines()):
            stripped = line.strip()
            if not stripped or stripped.startswith("%%"):
                continue
            violations.extend(self._find_unquoted_in_line(line=stripped, line_number=base_line + offset, severity=severity))
        return violations

    def _find_unquoted_in_line(self, line: str, line_number: int, severity: ViolationSeverity) -> list[PolicyViolation]:
        patterns = (
            MERMAID_UNQUOTED_EDGE_PATTERN,
            MERMAID_UNQUOTED_BRACKET_PATTERN,
            MERMAID_UNQUOTED_BRACE_PATTERN,
            MERMAID_UNQUOTED_PAREN_PATTERN,
        )
        matches = [m.group(0) for pat in patterns for m in pat.finditer(line)]
        return [
            PolicyViolation(
                rule_name=self.rule_name,
                field="body",
                rejected_value=snippet,
                message=f"Label Mermaid sem aspas duplas na linha {line_number}: '{snippet}'.",
                severity=severity,
                suggested_action='Envolva todos os labels de nos e arestas Mermaid em aspas duplas (ex.: ["Label"], {"Decisao?"}, -->|"Aresta"|).',
            )
            for snippet in matches
        ]


class CalloutConstraintsRule:
    """Validates Obsidian callout count limit and allowed types outside code blocks."""

    def __init__(self, max_callouts: int = MAX_CALLOUTS_DEFAULT, advisory_only: bool = False) -> None:
        self.rule_name: str = "CalloutConstraintsRule"
        self._max_callouts = max_callouts
        self._advisory_only = advisory_only

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        callouts = self._extract_callouts(prose=note.body.prose)
        severity = ViolationSeverity.WARNING if self._advisory_only else ViolationSeverity.ERROR
        violations = self._find_disallowed_types(callouts=callouts, severity=severity)

        if len(callouts) > self._max_callouts:
            violations.append(
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="body",
                    rejected_value=f"{len(callouts)} callouts",
                    message=f"A nota excede o limite maximo de {self._max_callouts} callouts (encontrados {len(callouts)}).",
                    severity=severity,
                    suggested_action=f"Reduza o numero de callouts para no maximo {self._max_callouts}, integrando o conteudo na prosa.",
                )
            )
        return violations

    def _extract_callouts(self, prose: str) -> list[tuple[int, str]]:
        found: list[tuple[int, str]] = []
        in_fence = False
        for line_num, line in enumerate(prose.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_fence = not in_fence
                continue
            if not in_fence and (match := CALLOUT_LINE_PATTERN.match(line)) is not None:
                found.append((line_num, match.group(1).upper()))
        return found

    def _find_disallowed_types(self, callouts: list[tuple[int, str]], severity: ViolationSeverity) -> list[PolicyViolation]:
        allowed_str = ", ".join(sorted(ALLOWED_CALLOUT_TYPES))
        return [
            PolicyViolation(
                rule_name=self.rule_name,
                field="body",
                rejected_value=f"[!{callout_type}]",
                message=f"Tipo de callout nao permitido na linha {line_num}: '[!{callout_type}]'. Permitidos: {allowed_str}.",
                severity=severity,
                suggested_action=f"Substitua o callout por um dos tipos permitidos ({allowed_str}) ou converta em prosa.",
            )
            for line_num, callout_type in callouts
            if callout_type not in ALLOWED_CALLOUT_TYPES
        ]
