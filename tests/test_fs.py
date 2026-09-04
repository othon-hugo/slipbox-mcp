"""
Tests for resilient filesystem operations, blast-radius containment, and atomic rollbacks.
"""

import threading
from pathlib import Path
from unittest.mock import patch

import pytest

from slipbox_mcp.exceptions import (
    PathTraversalError,
)
from slipbox_mcp.fs import (
    atomic_write_text,
    safe_resolve_child,
)
from slipbox_mcp.models import (
    LinkNotesInput,
    UnlinkNotesInput,
)
from slipbox_mcp.validator import TimestampGenerator
from slipbox_mcp.vault import SlipboxVault


def test_safe_resolve_child_resolves_valid_relative_path(tmp_path: Path) -> None:
    # Arrange
    sandbox = tmp_path / "vault"
    sandbox.mkdir()
    child_file = "notes/20260530121554.test.md"

    # Act
    resolved = safe_resolve_child(root_path=sandbox, candidate=child_file)

    # Assert
    assert resolved == (sandbox / child_file).resolve()
    assert resolved.is_relative_to(sandbox.resolve())


def test_safe_resolve_child_rejects_parent_traversal(tmp_path: Path) -> None:
    # Arrange
    sandbox = tmp_path / "vault"
    sandbox.mkdir()
    traversal_candidate = "../../etc/passwd"

    # Act & Assert
    with pytest.raises(PathTraversalError) as exc_info:
        safe_resolve_child(root_path=sandbox, candidate=traversal_candidate)

    assert "escapes sandbox root" in str(exc_info.value)


def test_safe_resolve_child_rejects_nested_traversal(tmp_path: Path) -> None:
    # Arrange
    sandbox = tmp_path / "vault"
    sandbox.mkdir()
    traversal_candidate = "inbox/../../outside.md"

    # Act & Assert
    with pytest.raises(PathTraversalError):
        safe_resolve_child(root_path=sandbox, candidate=traversal_candidate)


def test_atomic_write_text_creates_file_and_parents(tmp_path: Path) -> None:
    # Arrange
    target_file = tmp_path / "nested" / "dir" / "atomic.txt"
    content = "Atomic file content verification."

    # Act
    atomic_write_text(target_path=target_file, content=content)

    # Assert
    assert target_file.exists()
    assert target_file.read_text(encoding="utf-8") == content


def test_timestamp_generator_concurrent_monotonic_uniqueness() -> None:
    # Arrange
    generator = TimestampGenerator()
    generated_ids: list[str] = []
    lock = threading.Lock()
    num_threads = 8
    ids_per_thread = 20

    def worker() -> None:
        for _ in range(ids_per_thread):
            ts_id, _ = generator.generate()
            with lock:
                generated_ids.append(ts_id)

    # Act
    threads = [threading.Thread(target=worker) for _ in range(num_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # Assert: All IDs must be unique and valid
    total_expected = num_threads * ids_per_thread
    assert len(generated_ids) == total_expected
    assert len(set(generated_ids)) == total_expected
    assert generated_ids == sorted(generated_ids)


def test_link_notes_bidirectional_compensating_rollback_on_target_failure(
    vault: SlipboxVault,
) -> None:
    # Arrange: Source note is Aparato Estatal (inbox), Target is Estado (notes)
    source_doc = vault.get_note("20260530121138")
    assert source_doc is not None
    source_path = Path(source_doc.absolute_path)
    original_source_content = source_path.read_text(encoding="utf-8")

    payload = LinkNotesInput(
        source_id_or_path="20260530121138",
        target_slug_or_id="20260530121554",
        description="Rollback test connection",
        bidirectional=True,
        block_type="link-block",
    )

    # Act: Simulate failure during the second step (writing target note)
    call_count = 0
    real_atomic_write = atomic_write_text

    def failing_second_write(target_path: Path, content: str, encoding: str = "utf-8") -> None:
        nonlocal call_count
        call_count += 1
        if call_count == 2:
            raise OSError("Simulated disk I/O failure on target note.")
        real_atomic_write(target_path=target_path, content=content, encoding=encoding)

    with patch("slipbox_mcp.vault.atomic_write_text", side_effect=failing_second_write):
        with pytest.raises(OSError, match="Simulated disk I/O failure"):
            vault.link_notes(payload=payload)

    # Assert: Source note MUST be restored to original content via compensating rollback
    restored_content = source_path.read_text(encoding="utf-8")
    assert restored_content == original_source_content
    assert "Rollback test connection" not in restored_content


def test_unlink_notes_bidirectional_compensating_rollback_on_target_failure(
    vault: SlipboxVault,
) -> None:
    # Arrange: Aparato Estatal already links to Estado
    source_doc = vault.get_note("20260530121138")
    assert source_doc is not None
    source_path = Path(source_doc.absolute_path)
    original_source_content = source_path.read_text(encoding="utf-8")

    payload = UnlinkNotesInput(
        source_id_or_path="20260530121138",
        target_slug_or_id="20260530121554",
        bidirectional=True,
        block_type="link-block",
    )

    # Act: Simulate failure during the second step
    call_count = 0
    real_atomic_write = atomic_write_text

    def failing_second_write(target_path: Path, content: str, encoding: str = "utf-8") -> None:
        nonlocal call_count
        call_count += 1
        if call_count == 2:
            raise OSError("Simulated error on target note unlink.")
        real_atomic_write(target_path=target_path, content=content, encoding=encoding)

    with patch("slipbox_mcp.vault.atomic_write_text", side_effect=failing_second_write):
        with pytest.raises(OSError, match="Simulated error on target note unlink"):
            vault.unlink_notes(payload=payload)

    # Assert: Source note MUST be restored to original content
    restored_content = source_path.read_text(encoding="utf-8")
    assert restored_content == original_source_content
    assert "20260530121554" in restored_content


def test_get_note_rejects_path_traversal_attempts(vault: SlipboxVault) -> None:
    # Arrange & Act: Try to fetch outside path
    result = vault.get_note("../../etc/passwd")

    # Assert: Must safely return None without accessing external files
    assert result is None
