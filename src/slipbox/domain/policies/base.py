"""Core policy abstractions, severity enums, and evaluation result models."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any, Final, Protocol

from slipbox.domain.enums import VaultFolder
from slipbox.domain.models import Note

MIN_LINKS_DEFAULT: Final[int] = 5
MIN_GLOSSARY_ITEMS_DEFAULT: Final[int] = 5
MIN_PROSE_LENGTH_DEFAULT: Final[int] = 1000
RECOMMENDED_PROSE_LENGTH_DEFAULT: Final[int] = 8000
MIN_ABSTRACT_LENGTH_DEFAULT: Final[int] = 100
MAX_ABSTRACT_LENGTH_DEFAULT: Final[int] = 300
MAX_CALLOUTS_DEFAULT: Final[int] = 4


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
