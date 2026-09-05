"""
Configuration management and path resolution for the Slipbox MCP Server.
"""

import os
from pathlib import Path
from typing import Final

# [Constants & Invariants]

ENV_SLIPBOX_PATH: Final[str] = "SLIPBOX_PATH"
FOLDER_INBOX: Final[str] = "inbox"
FOLDER_NOTES: Final[str] = "notes"
FOLDER_MAPS: Final[str] = "maps"
FOLDER_TEMPLATES: Final[str] = "templates"
FOLDER_ATTACHMENTS: Final[str] = "attachments"
FOLDER_ARCHIVE: Final[str] = "archive"
FOLDER_DATABASE: Final[str] = "vault"
DATABASE_FILENAME: Final[str] = "vault.db"

REQUIRED_DIRECTORIES: Final[tuple[str, ...]] = (
    FOLDER_INBOX,
    FOLDER_NOTES,
)


# [Domain Class]


class SlipboxConfig:
    """Manages paths and runtime environment settings for the Slipbox vault."""

    def __init__(self, root_path: Path | str | None = None) -> None:
        resolved = self._resolve_root_path(candidate=root_path)
        self._root_path: Path = resolved

    @property
    def root_path(self) -> Path:
        """The absolute root directory of the Slipbox vault."""
        return self._root_path

    @property
    def inbox_path(self) -> Path:
        """Absolute path to the inbox directory."""
        return self._root_path / FOLDER_INBOX

    @property
    def notes_path(self) -> Path:
        """Absolute path to the permanent notes directory."""
        return self._root_path / FOLDER_NOTES

    @property
    def maps_path(self) -> Path:
        """Absolute path to the maps directory."""
        return self._root_path / FOLDER_MAPS

    @property
    def templates_path(self) -> Path:
        """Absolute path to the templates directory."""
        return self._root_path / FOLDER_TEMPLATES

    @property
    def attachments_path(self) -> Path:
        """Absolute path to the attachments directory."""
        return self._root_path / FOLDER_ATTACHMENTS

    @property
    def archive_path(self) -> Path:
        """Absolute path to the archive directory."""
        return self._root_path / FOLDER_ARCHIVE

    @property
    def database_dir(self) -> Path:
        """Absolute path to the internal vault database directory."""
        return self._root_path / FOLDER_DATABASE

    @property
    def database_path(self) -> Path:
        """Absolute path to the SQLite vault database file."""
        return self.database_dir / DATABASE_FILENAME

    # [Public Verification & Path Normalization]

    def to_relative_vault_path(self, target: Path | str) -> str:
        """Converts an absolute or relative path to a normalized vault-relative string."""
        resolved = Path(target).resolve()
        try:
            return str(resolved.relative_to(self._root_path))
        except ValueError:
            target_path = Path(target)
            if not target_path.is_absolute():
                return str(target_path)
            raise ValueError(f"Path '{target}' is not located inside vault root '{self._root_path}'.")

    def is_valid_vault(self) -> bool:
        """Checks if the configured path contains the essential Slipbox directories."""
        if not self._root_path.exists() or not self._root_path.is_dir():
            return False

        for folder_name in REQUIRED_DIRECTORIES:
            target = self._root_path / folder_name
            if not target.exists() or not target.is_dir():
                return False

        return True

    def ensure_directories_exist(self) -> None:
        """Ensures all standard Slipbox directories exist."""
        for folder in (
            self.inbox_path,
            self.notes_path,
            self.maps_path,
            self.templates_path,
            self.attachments_path,
            self.archive_path,
            self.database_dir,
        ):
            folder.mkdir(parents=True, exist_ok=True)

    # [Private Resolution Helpers]

    def _resolve_root_path(self, candidate: Path | str | None) -> Path:
        if candidate is not None:
            resolved = Path(candidate).expanduser().resolve()
            return resolved

        env_val = os.getenv(ENV_SLIPBOX_PATH)
        if env_val:
            return Path(env_val).expanduser().resolve()

        cwd = Path.cwd().resolve()
        if self._check_path_has_slipbox_layout(path=cwd):
            return cwd

        parent = cwd.parent
        if self._check_path_has_slipbox_layout(path=parent):
            return parent

        # Fallback to current working directory
        return cwd

    def _check_path_has_slipbox_layout(self, path: Path) -> bool:
        if not path.is_dir():
            return False

        for folder_name in REQUIRED_DIRECTORIES:
            target = path / folder_name
            if not target.is_dir():
                return False

        return True


__all__: Final[list[str]] = [
    "DATABASE_FILENAME",
    "ENV_SLIPBOX_PATH",
    "FOLDER_ARCHIVE",
    "FOLDER_ATTACHMENTS",
    "FOLDER_DATABASE",
    "FOLDER_INBOX",
    "FOLDER_MAPS",
    "FOLDER_NOTES",
    "FOLDER_TEMPLATES",
    "REQUIRED_DIRECTORIES",
    "SlipboxConfig",
]
