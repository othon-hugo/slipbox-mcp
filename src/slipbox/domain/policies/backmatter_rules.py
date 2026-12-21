"""Backmatter delimiter, link-block, and glossary-block validation rules."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Final

from slipbox.domain.models import GlossaryEntry, LinkEntry, Note
from slipbox.domain.policies.base import (
    MIN_GLOSSARY_ITEMS_DEFAULT,
    MIN_LINKS_DEFAULT,
    PolicyContext,
    PolicyViolation,
    ViolationSeverity,
)

VAGUE_LINK_DESCRIPTIONS: Final[frozenset[str]] = frozenset(
    {
        "ver tambem",
        "ver também",
        "veja tambem",
        "veja também",
        "relacionado",
        "tema conexo",
        "conceito relacionado",
        "see also",
        "related",
        "related concept",
        "bom consultar",
    }
)
INDENTED_DELIMITER_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[ \t]+%%(?:\s*(?:link-block|glossary-block))?\s*$")


class ColumnZeroDelimitersRule:
    """Validates that backmatter delimiters start strictly at column 0 outside code blocks."""

    def __init__(self) -> None:
        self.rule_name: str = "ColumnZeroDelimitersRule"

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        violations: list[PolicyViolation] = []
        in_fence = False

        for line_num, line in enumerate(note.body.raw_text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                in_fence = not in_fence
                continue
            if not in_fence and INDENTED_DELIMITER_PATTERN.match(line):
                violations.append(
                    PolicyViolation(
                        rule_name=self.rule_name,
                        field="backmatter",
                        rejected_value=line,
                        message=f"Delimitador de backmatter indentado na linha {line_num}: deve iniciar estritamente na coluna 0.",
                        severity=ViolationSeverity.ERROR,
                        suggested_action="Remova espacos iniciais antes de '%% link-block', '%% glossary-block' ou '%%'.",
                    )
                )

        return violations


class LinkBlockAnchorsRule:
    """Validates the link-block for connection count, resolution, duplicates, and descriptions."""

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
            violations.extend(
                self._find_unresolved_link_violations(
                    links=links,
                    file_exists=context.file_exists_lookup,
                    severity=severity,
                )
            )

        violations.extend(self._find_link_quality_violations(note=note, severity=severity))
        return violations

    def _find_unresolved_link_violations(
        self,
        links: list[LinkEntry],
        file_exists: Callable[[str], bool],
        severity: ViolationSeverity,
    ) -> list[PolicyViolation]:
        return [
            PolicyViolation(
                rule_name=self.rule_name,
                field="link_block",
                rejected_value=entry.target.target,
                message=f"Conexao no link-block aponta para arquivo inexistente: '{entry.target.target}'.",
                severity=severity,
                suggested_action="Corrija a referencia ou crie a nota de destino antes de promover.",
            )
            for entry in links
            if entry.target.is_file_reference and not file_exists(entry.target.target)
        ]

    def _find_link_quality_violations(self, note: Note, severity: ViolationSeverity) -> list[PolicyViolation]:
        violations: list[PolicyViolation] = []
        seen_targets: set[str] = set()
        for entry in note.body.link_entries:
            violations.extend(self._validate_single_link_entry(entry=entry, note=note, seen_targets=seen_targets, severity=severity))
        return violations

    def _validate_single_link_entry(
        self,
        entry: LinkEntry,
        note: Note,
        seen_targets: set[str],
        severity: ViolationSeverity,
    ) -> list[PolicyViolation]:
        issues: list[PolicyViolation] = []
        target_key = entry.target.target.lower()
        if target_key in seen_targets:
            issues.append(self._make_link_violation(rejected=entry.target.target, message=f"Link duplicado no link-block: '{entry.target.target}'.", action="Remova a entrada duplicada com remove_note_link.", severity=severity))
        seen_targets.add(target_key)

        if entry.target.extract_note_id() == note.metadata.id:
            issues.append(
                self._make_link_violation(rejected=entry.target.target, message=f"Auto-link proibido no link-block: '{entry.target.target}' aponta para a propria nota.", action="Remova o auto-link com remove_note_link.", severity=severity)
            )

        desc_norm = entry.description.strip().lower().rstrip(".")
        if not desc_norm or desc_norm in VAGUE_LINK_DESCRIPTIONS:
            issues.append(
                self._make_link_violation(
                    rejected=entry.description, message=f"Descricao vazia ou vaga para o link '{entry.target.target}': '{entry.description}'.", action="Substitua por uma frase conceitual substantiva explicando a relacao.", severity=severity
                )
            )

        return issues

    def _make_link_violation(self, rejected: str, message: str, action: str, severity: ViolationSeverity) -> PolicyViolation:
        return PolicyViolation(
            rule_name=self.rule_name,
            field="link_block",
            rejected_value=rejected,
            message=message,
            severity=severity,
            suggested_action=action,
        )


class GlossaryBlockRule:
    """Validates the glossary-block for conceptual density, duplicates, and cognitive pegs."""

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

        seen_terms: set[str] = set()
        for entry in glossary:
            violations.extend(self._validate_glossary_entry(entry=entry, seen_terms=seen_terms, severity=severity))

        return violations

    def _validate_glossary_entry(
        self,
        entry: GlossaryEntry,
        seen_terms: set[str],
        severity: ViolationSeverity,
    ) -> list[PolicyViolation]:
        issues: list[PolicyViolation] = []
        term_key = entry.term.target.lower()
        if term_key in seen_terms:
            issues.append(
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="glossary_block",
                    rejected_value=entry.term.target,
                    message=f"Termo duplicado no glossary-block: '{entry.term.target}'.",
                    severity=severity,
                    suggested_action="Remova o termo duplicado com remove_glossary_term.",
                )
            )
        seen_terms.add(term_key)

        definition = entry.definition.strip() if entry.definition else ""
        if not definition:
            issues.append(
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="glossary_block",
                    rejected_value=entry.term.target,
                    message=f"Termo '{entry.term.target}' possui definicao vazia no glossary-block.",
                    severity=severity,
                    suggested_action="Preencha a definicao do termo conceitual.",
                )
            )
        elif "—" not in definition and " - " not in definition:
            issues.append(
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="glossary_block",
                    rejected_value=entry.term.target,
                    message=f"Termo '{entry.term.target}' sem separador mnemonico ('—' ou ' - ') para cognitive peg no glossary-block.",
                    severity=ViolationSeverity.WARNING,
                    suggested_action="Adicione uma analogia ou modelo mental apos '—' na definicao do termo.",
                )
            )

        return issues
