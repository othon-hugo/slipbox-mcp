"""Configuration and path resolution for the Slipbox vault."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from slipbox.domain.enums import VaultFolder

CANONICAL_VAULT_ENV_VAR: Final[str] = "SLIPBOX_PATH"

__all__ = [
    "CANONICAL_VAULT_ENV_VAR",
    "SlipboxConfig",
]


@dataclass(frozen=True)
class SlipboxConfig:
    """Encapsulates vault paths, database locations, and folder resolution."""

    vault_root: Path

    def __post_init__(self) -> None:
        object.__setattr__(self, "vault_root", self.vault_root.resolve())

    @property
    def inbox_dir(self) -> Path:
        """Absolute path to inbox/."""
        return self.vault_root / VaultFolder.INBOX.value

    @property
    def notes_dir(self) -> Path:
        """Absolute path to notes/."""
        return self.vault_root / VaultFolder.NOTES.value

    @property
    def archive_dir(self) -> Path:
        """Absolute path to archive/."""
        return self.vault_root / VaultFolder.ARCHIVE.value

    @property
    def maps_dir(self) -> Path:
        """Absolute path to maps/."""
        return self.vault_root / VaultFolder.MAPS.value

    @property
    def db_path(self) -> Path:
        """Location of the SQLite read model database."""
        return self.vault_root / ".slipbox.db"

    def folder_dir(self, folder: VaultFolder) -> Path:
        """Returns the physical directory corresponding to a VaultFolder enum."""
        return self.vault_root / folder.value

    def ensure_vault_structure(self) -> None:
        """Ensures all standard vault directories exist on disk."""
        self.inbox_dir.mkdir(parents=True, exist_ok=True)
        self.notes_dir.mkdir(parents=True, exist_ok=True)
        self.archive_dir.mkdir(parents=True, exist_ok=True)
        self.maps_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_env(cls) -> SlipboxConfig:
        """Discovers vault root from environment variable or cwd."""
        env_path = os.environ.get(CANONICAL_VAULT_ENV_VAR)
        root = Path(env_path) if env_path else Path.cwd()

        return cls(vault_root=root)
