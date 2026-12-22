"""Tests for slipbox-cli output formatting helpers."""

import json

import pytest
import typer

from slipbox.application.dtos import ToolResult
from slipbox.interfaces.cli.output import print_error, print_result


def test_print_result_emits_json_by_default(capsys: pytest.CaptureFixture[str]) -> None:
    result = ToolResult(success=True, data={"notes": 5})
    print_result(result=result, as_json=True)
    captured = capsys.readouterr()
    parsed = json.loads(captured.out)
    assert parsed["success"] is True
    assert parsed["data"]["notes"] == 5


def test_print_result_emits_plain_text_when_not_json(capsys: pytest.CaptureFixture[str]) -> None:
    result = ToolResult(success=True, data={"notes": 5})
    print_result(result=result, as_json=False)
    captured = capsys.readouterr()
    assert "success" in captured.out
    assert captured.out.strip().startswith("success")


def test_print_error_raises_exit_code_1() -> None:
    with pytest.raises(typer.Exit) as exc_info:
        print_error("something went wrong")
    assert exc_info.value.exit_code == 1
