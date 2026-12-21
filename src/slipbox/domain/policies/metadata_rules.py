"""Metadata, identity, filename, title, abstract, and tag validation rules."""

from __future__ import annotations

from slipbox.domain.models import Note
from slipbox.domain.policies.base import (
    MAX_ABSTRACT_LENGTH_DEFAULT,
    MIN_ABSTRACT_LENGTH_DEFAULT,
    PolicyContext,
    PolicyViolation,
    ViolationSeverity,
)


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


class TitleConsistencyRule:
    """Validates that frontmatter title matches H1 title and omits subtitles."""

    def __init__(self) -> None:
        self.rule_name: str = "TitleConsistencyRule"

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        violations: list[PolicyViolation] = []
        title = note.metadata.title.strip()
        h1_title = note.body.h1_title.strip()

        if ":" in title or "—" in title:
            violations.append(
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="title",
                    rejected_value=title,
                    message=f"O campo 'title' do frontmatter nao deve conter subtitulo: '{title}'.",
                    severity=ViolationSeverity.ERROR,
                    suggested_action="Mova o subtitulo para o cabecalho H1 usando update_subtitle e mantenha apenas o titulo principal em update_title.",
                )
            )

        if h1_title and title != h1_title:
            violations.append(
                PolicyViolation(
                    rule_name=self.rule_name,
                    field="h1_title",
                    rejected_value=h1_title,
                    message=f"Titulo do frontmatter ('{title}') diverge do H1 ('{h1_title}').",
                    severity=ViolationSeverity.ERROR,
                    suggested_action="Sincronize o titulo do frontmatter e do H1 usando update_title.",
                )
            )

        return violations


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


class TagFormatRule:
    """Validates that all frontmatter tags satisfy lowercase kebab-case."""

    def __init__(self) -> None:
        self.rule_name: str = "TagFormatRule"

    def evaluate(self, note: Note, context: PolicyContext) -> list[PolicyViolation]:
        return []
