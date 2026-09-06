"""Unit tests for command-line interface arguments and handlers."""

from __future__ import annotations

import io
from pathlib import Path
from unittest.mock import patch

import pytest

from slipbox import __version__
from slipbox.infrastructure.config import SlipboxConfig
from slipbox.interfaces.cli.main import (
    CliSchema,
    SlipboxArgumentParser,
    create_parser,
    main,
    sync_database,
)


def test_parser_defaults(tmp_path: Path) -> None:
    parser = create_parser()
    args = parser.parse_args(["--path", str(tmp_path)])
    assert args.path == tmp_path
    assert args.slipbox_path == tmp_path
    assert args.transport == "stdio"
    assert args.host == "127.0.0.1"
    assert args.port == 8000
    assert args.sync_db is False


def test_parser_missing_required_path_raises_error() -> None:
    parser = create_parser()
    with pytest.raises(SystemExit):
        parser.parse_args([])


def test_parser_custom_arguments(tmp_path: Path) -> None:
    parser = create_parser()
    args = parser.parse_args(
        [
            "--path",
            str(tmp_path),
            "--transport",
            "sse",
            "--host",
            "0.0.0.0",
            "-P",
            "9000",
            "--sync-db",
        ]
    )
    assert args.path == tmp_path
    assert args.slipbox_path == tmp_path
    assert args.transport == "sse"
    assert args.host == "0.0.0.0"
    assert args.port == 9000
    assert args.sync_db is True


def test_cli_version_flag(capsys: pytest.CaptureFixture[str]) -> None:
    parser = create_parser()
    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["--version"])
    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert __version__ in captured.out


def test_sync_database_rebuilds_empty_vault(tmp_path: Path) -> None:
    config = SlipboxConfig(vault_root=tmp_path / "vault")
    notes_count, canvases_count = sync_database(config=config)
    assert notes_count == 0
    assert canvases_count == 0
    assert config.db_path.exists()


def test_cli_main_sync_db_execution(tmp_path: Path) -> None:
    vault_dir = tmp_path / "cli_vault"
    output_buffer = io.StringIO()

    with patch("sys.stdout", output_buffer):
        exit_code = main(["--path", str(vault_dir), "--sync-db"])

    assert exit_code == 0
    assert "Successfully synchronized database" in output_buffer.getvalue()


def test_parser_returns_typed_clischema(tmp_path: Path) -> None:
    parser = create_parser()
    assert isinstance(parser, SlipboxArgumentParser)
    args = parser.parse_args(["--path", str(tmp_path)])
    assert isinstance(args, CliSchema)
    assert args.path == tmp_path
    assert args.log_level == "INFO"


def test_parser_shorthand_arguments(tmp_path: Path) -> None:
    parser = create_parser()
    args = parser.parse_args(
        [
            "-p",
            str(tmp_path),
            "-t",
            "streamable-http",
            "-H",
            "0.0.0.0",
            "-P",
            "8888",
            "--log-level",
            "DEBUG",
        ]
    )
    assert args.path == tmp_path
    assert args.slipbox_path == tmp_path
    assert args.transport == "streamable-http"
    assert args.host == "0.0.0.0"
    assert args.port == 8888
    assert args.log_level == "DEBUG"


def test_parser_invalid_port_raises_error(tmp_path: Path) -> None:
    parser = create_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["--path", str(tmp_path), "--port", "70000"])

    with pytest.raises(SystemExit):
        parser.parse_args(["--path", str(tmp_path), "--port", "not-a-number"])


def test_clischema_to_config(tmp_path: Path) -> None:
    schema = CliSchema(path=tmp_path)
    config = schema.to_config()
    assert config.vault_root == tmp_path.resolve()


def test_clischema_to_config_env_fallback(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SLIPBOX_PATH", str(tmp_path))
    schema = CliSchema()
    config = schema.to_config()
    assert config.vault_root == tmp_path.resolve()


def test_parser_normalize_filenames_flag(tmp_path: Path) -> None:
    parser = create_parser()
    args = parser.parse_args(["-p", str(tmp_path), "--normalize-filenames"])
    assert args.normalize_filenames is True


def test_main_executes_normalize_filenames(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # Arrange vault
    inbox = tmp_path / "inbox"
    (tmp_path / "notes").mkdir()
    (tmp_path / "archive").mkdir()
    (tmp_path / "maps").mkdir()
    inbox.mkdir()

    note = inbox / "20260530121915.administração-pública.md"
    note.write_text(
        "---\n"
        'id: "20260530121915"\n'
        'title: "Administração Pública"\n'
        'date: "2026-05-30 12:19:15"\n'
        'language: "pt"\n'
        "tags: []\n"
        "alias: []\n"
        "---\n\n"
        "# Administração Pública\n\n"
        "Conteudo de teste.\n",
        encoding="utf-8",
    )

    exit_code = main(["-p", str(tmp_path), "--normalize-filenames"])
    assert exit_code == 0

    captured = capsys.readouterr()
    assert "Successfully normalized vault: 1 notes renamed" in captured.out
    assert (inbox / "20260530121915.administracao-publica.md").exists()
    assert not note.exists()
