"""
Domain-specific exceptions for Slipbox MCP Server.

Provides context-enriched, actionable error encapsulation conforming to resilient
service design and readable code standards.
"""

from typing import Final


# [Domain Base Exception]


class SlipboxError(Exception):
    """Base domain exception for all Slipbox operations."""

    def __init__(self, message: str, hint: str | None = None) -> None:
        self.message: str = message
        self.hint: str | None = hint

        full_message = f"{message} (Hint: {hint})" if hint else message
        super().__init__(full_message)


# [Context-Enriched Error Subclasses]


class NoteNotFoundError(SlipboxError, FileNotFoundError):
    """Raised when a requested note cannot be located by ID, title, or path."""

    def __init__(
        self,
        identifier: str,
        hint: str = "Verify the 14-digit timestamp ID or relative path in inbox/ or notes/.",
    ) -> None:
        self.identifier: str = identifier
        message = f"Note '{identifier}' could not be found in the vault."
        super().__init__(message=message, hint=hint)


class DuplicateNoteError(SlipboxError, FileExistsError):
    """Raised when an operation would overwrite an existing note without authorization."""

    def __init__(
        self,
        target_path: str,
        hint: str = "Pass force=True or choose a different title to avoid filename collision.",
    ) -> None:
        self.target_path: str = target_path
        message = f"Destination note file '{target_path}' already exists."
        super().__init__(message=message, hint=hint)


class VaultValidationError(SlipboxError, ValueError):
    """Raised when note frontmatter or permanent note integrity fails validation."""

    def __init__(
        self,
        errors: list[str],
        hint: str = "Correct the listed schema or structure violations before continuing.",
    ) -> None:
        self.errors: list[str] = errors
        error_list_str = "; ".join(errors)
        message = f"Validation failed: {error_list_str}."
        super().__init__(message=message, hint=hint)


class PathTraversalError(SlipboxError, PermissionError):
    """Raised when an identifier or path attempts to break out of the vault sandbox root."""

    def __init__(
        self,
        attempted_path: str,
        sandbox_root: str,
        hint: str = "Ensure all paths are relative to the vault root without '..' parent traversals.",
    ) -> None:
        self.attempted_path: str = attempted_path
        self.sandbox_root: str = sandbox_root
        message = (
            f"Security violation: path '{attempted_path}' escapes sandbox root '{sandbox_root}'."
        )
        super().__init__(message=message, hint=hint)


class InvalidBlockTypeError(SlipboxError, ValueError):
    """Raised when a non-idempotent operation targets an unsupported backmatter block."""

    def __init__(
        self,
        block_type: str,
        allowed_blocks: list[str] | tuple[str, ...],
        hint: str = "Specify either 'link-block' or 'glossary-block'. The 'all' target is not allowed for mutations.",
    ) -> None:
        self.block_type: str = block_type
        self.allowed_blocks: list[str] = list(allowed_blocks)
        message = (
            f"Invalid block_type '{block_type}'. Allowed mutation blocks are: {sorted(self.allowed_blocks)}."
        )
        super().__init__(message=message, hint=hint)


class InvalidQueryError(SlipboxError, ValueError):
    """Raised when a search query or regular expression pattern is malformed."""

    def __init__(
        self,
        query: str,
        reason: str,
        hint: str = "Check regex syntax or disable regex mode to perform literal substring matching.",
    ) -> None:
        self.query: str = query
        self.reason: str = reason
        message = f"Invalid search pattern '{query}': {reason}."
        super().__init__(message=message, hint=hint)


__all__: Final[list[str]] = [
    "DuplicateNoteError",
    "InvalidBlockTypeError",
    "InvalidQueryError",
    "NoteNotFoundError",
    "PathTraversalError",
    "SlipboxError",
    "VaultValidationError",
]
