"""Two-phase atomic I/O, safe path resolution, and multi-file rollback context."""

from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import TracebackType
from typing import Final, Self

BACKUP_TIMESTAMP_FORMAT: Final[str] = "%Y%m%dT%H%M%SZ"
MAX_BACKUP_COLLISION_ATTEMPTS: Final[int] = 1000

__all__ = [
    "BACKUP_TIMESTAMP_FORMAT",
    "MAX_BACKUP_COLLISION_ATTEMPTS",
    "MultiFileAtomicContext",
    "allocate_backup_path",
    "atomic_write",
    "safe_resolve_relative_path",
]


def allocate_backup_path(
    target_path: Path,
    timestamp: datetime | None = None,
) -> Path:
    """Allocates a collision-free UTC timestamped backup path beside target_path."""
    utc_now = _normalize_utc_timestamp(timestamp=timestamp)
    stamp = utc_now.strftime(BACKUP_TIMESTAMP_FORMAT)
    base_name = f"{target_path.name}.bak.{stamp}"
    candidate = target_path.parent / base_name

    if not candidate.exists():
        return candidate

    return _resolve_colliding_backup_path(parent=target_path.parent, base_name=base_name)


def _normalize_utc_timestamp(timestamp: datetime | None) -> datetime:
    if timestamp is None:
        return datetime.now(tz=timezone.utc)

    if timestamp.tzinfo is None:
        return timestamp.replace(tzinfo=timezone.utc)

    return timestamp.astimezone(tz=timezone.utc)


def _resolve_colliding_backup_path(parent: Path, base_name: str) -> Path:
    for suffix in range(1, MAX_BACKUP_COLLISION_ATTEMPTS + 1):
        candidate = parent / f"{base_name}.{suffix}"

        if not candidate.exists():
            return candidate

    raise RuntimeError(f"Failed to allocate collision-free backup path under '{parent}' for '{base_name}' after {MAX_BACKUP_COLLISION_ATTEMPTS} attempts.")


def safe_resolve_relative_path(vault_root: Path, relative_path: str) -> Path:
    """Safely resolves a relative path against vault root, rejecting traversal attempts."""
    clean_path = relative_path.strip().replace("\\", "/")

    if clean_path.startswith("/") or Path(clean_path).is_absolute():
        raise ValueError(f"Path must be relative to vault root and cannot escape boundaries: '{relative_path}'")

    parts = clean_path.split("/")
    if ".." in parts:
        raise ValueError(f"Path must be relative to vault root and cannot escape boundaries: '{relative_path}'")

    root_resolved = vault_root.resolve()
    target_resolved = (root_resolved / clean_path).resolve()

    try:
        target_resolved.relative_to(root_resolved)
    except ValueError as exc:
        raise ValueError(f"Path must be relative to vault root and cannot escape boundaries: '{relative_path}'") from exc

    return target_resolved


def atomic_write(target_path: Path, content: str) -> None:
    """Atomically writes string content to target_path using a temporary sibling file."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.parent / f".tmp.{os.getpid()}.{uuid.uuid4().hex}"

    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())

        os.replace(tmp_path, target_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


class MultiFileAtomicContext:
    """Context manager managing atomic updates and rollbacks across multiple files."""

    def __init__(self) -> None:
        self._backups: dict[Path, str | None] = {}
        self._modified: list[Path] = []

    def __enter__(self) -> Self:
        return self

    def write(self, target_path: Path, content: str) -> None:
        """Records a backup of the original state and executes an atomic write."""
        resolved = target_path.resolve()

        if resolved not in self._backups:
            if resolved.exists():
                self._backups[resolved] = resolved.read_text(encoding="utf-8")
            else:
                self._backups[resolved] = None

        atomic_write(target_path=resolved, content=content)
        self._modified.append(resolved)

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Rolls back all changes if an exception occurred during the context block."""
        if exc_type is not None:
            self._rollback()

    def _rollback(self) -> None:
        for path, original_content in self._backups.items():
            self._restore_backup(path=path, original_content=original_content)

    def _restore_backup(self, path: Path, original_content: str | None) -> None:
        try:
            if original_content is None:
                if path.exists():
                    path.unlink()
            else:
                atomic_write(target_path=path, content=original_content)
        except OSError:
            pass
