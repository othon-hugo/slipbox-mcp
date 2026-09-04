"""
Filesystem operations with blast-radius containment and atomic writes.

Guarantees path confinement within the vault root and prevents corrupt or partial
file updates via write-sync-replace semantics.
"""

import os
import tempfile
from pathlib import Path
from typing import Final

from slipbox_mcp.exceptions import PathTraversalError

# [Constants & Invariants]

DEFAULT_ENCODING: Final[str] = "utf-8"
DEFAULT_DIR_MODE: Final[int] = 0o755
TEMP_PREFIX: Final[str] = ".tmp_"


# [Public API Entrypoints]


def safe_resolve_child(root_path: Path, candidate: Path | str) -> Path:
    """Resolves a child path and strictly verifies containment within root_path.

    Guards against directory traversal attacks (e.g. '../../etc/passwd' or absolute paths).
    Raises PathTraversalError if the candidate path escapes the designated sandbox root.
    """
    canonical_root = root_path.resolve()

    candidate_str = str(candidate).strip()
    if not candidate_str:
        return canonical_root

    # Strip leading slashes to prevent Path joining from discarding the root
    sanitized_candidate = candidate_str.lstrip("/\\")
    resolved_target = (canonical_root / sanitized_candidate).resolve()

    try:
        resolved_target.relative_to(canonical_root)
    except ValueError as exc:
        raise PathTraversalError(
            attempted_path=candidate_str,
            sandbox_root=str(canonical_root),
        ) from exc

    return resolved_target


def atomic_write_text(
    target_path: Path,
    content: str,
    encoding: str = DEFAULT_ENCODING,
) -> None:
    """Atomically writes text content to target_path using write-sync-replace semantics.

    Writes to a hidden temporary file in the target directory, forces filesystem sync,
    and replaces the destination atomically to avoid corrupted or partial reads.
    """
    target_dir = target_path.parent
    target_dir.mkdir(parents=True, exist_ok=True)

    temp_fd, temp_file_path = tempfile.mkstemp(
        prefix=TEMP_PREFIX,
        suffix=".tmp",
        dir=str(target_dir),
        text=True,
    )

    try:
        with os.fdopen(temp_fd, "w", encoding=encoding) as temp_file:
            temp_file.write(content)
            temp_file.flush()
            os.fsync(temp_file.fileno())

        os.replace(temp_file_path, target_path)
    except Exception:
        if os.path.exists(temp_file_path):
            try:
                os.unlink(temp_file_path)
            except OSError:
                pass
        raise


__all__: Final[list[str]] = [
    "DEFAULT_DIR_MODE",
    "DEFAULT_ENCODING",
    "TEMP_PREFIX",
    "atomic_write_text",
    "safe_resolve_child",
]
