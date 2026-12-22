"""Shell-independent MCP command resolution and non-destructive JSON config merging."""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Final

from slipbox.infrastructure.clients.registry import (
    ClientId,
    ClientSpec,
    McpScope,
    get_client_spec,
    resolve_mcp_config_path,
)
from slipbox.infrastructure.filesystem.atomic_io import (
    allocate_backup_path,
    atomic_write,
)

DEFAULT_SERVER_NAME: Final[str] = "slipbox"
SERVER_NAME_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$")
UVX_PACKAGE_NAME: Final[str] = "slipbox-mcp-server"
MCP_CONSOLE_SCRIPT_NAME: Final[str] = "slipbox-mcp"
UVX_BINARY_NAME: Final[str] = "uvx"
UVX_EPHEMERAL_MARKERS: Final[tuple[str, ...]] = ("uv/cache/archive-v", "uv\\cache\\archive-v")

__all__ = [
    "BackupPolicy",
    "DEFAULT_SERVER_NAME",
    "LauncherMode",
    "McpConfigMergePlan",
    "McpConfigWriteResult",
    "McpConfigurationError",
    "McpConfigureRequest",
    "ResolvedServerCommand",
    "SERVER_NAME_PATTERN",
    "build_server_entry",
    "plan_mcp_config_merge",
    "resolve_server_command",
    "write_mcp_config",
]


class LauncherMode(StrEnum):
    """Strategy used to invoke the Slipbox MCP server from GUI IDEs/clients."""

    AUTO = "auto"
    PYTHON = "python"
    BINARY = "binary"
    UVX = "uvx"


class BackupPolicy(StrEnum):
    """Backup behavior before mutating an existing client JSON config."""

    TIMESTAMPED = "timestamped"
    DISABLED = "disabled"


class McpConfigurationError(RuntimeError):
    """Actionable error raised when MCP client configuration fails closed."""

    def __init__(self, operation: str, target_path: Path | None, message: str, actionable_hint: str) -> None:
        super().__init__(message)
        self.operation = operation
        self.target_path = target_path
        self.message = message
        self.actionable_hint = actionable_hint


@dataclass(frozen=True)
class McpConfigureRequest:
    """Immutable parameter struct for planning and applying MCP client configuration."""

    client_id: ClientId
    scope: McpScope
    vault_root: Path
    server_name: str = DEFAULT_SERVER_NAME
    launcher: LauncherMode = LauncherMode.AUTO
    config_path_override: Path | None = None
    backup_policy: BackupPolicy = BackupPolicy.TIMESTAMPED

    def __post_init__(self) -> None:
        if not SERVER_NAME_PATTERN.match(self.server_name):
            raise McpConfigurationError(
                operation="validate_server_name",
                target_path=self.config_path_override,
                message=f"Invalid MCP server name '{self.server_name}'.",
                actionable_hint="Use 1-64 characters starting with alphanumeric and containing only letters, digits, '.', '_', or '-'.",
            )

        object.__setattr__(self, "vault_root", self.vault_root.resolve())


@dataclass(frozen=True)
class ResolvedServerCommand:
    """Resolved shell-independent command and arguments for launching slipbox-mcp."""

    command: str
    args: tuple[str, ...]
    launcher_used: LauncherMode
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class McpConfigMergePlan:
    """Pure merge plan computed before modifying a client's MCP JSON configuration."""

    client_id: ClientId
    config_path: Path
    root_key: str
    server_name: str
    server_entry: dict[str, object]
    merged_document: dict[str, object]
    is_changed: bool
    file_exists: bool
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class McpConfigWriteResult:
    """Outcome returned after atomically persisting a McpConfigMergePlan."""

    client_id: ClientId
    config_path: Path
    server_name: str
    is_changed: bool
    backup_path: str | None
    warnings: tuple[str, ...]


def resolve_server_command(
    vault_root: Path,
    launcher: LauncherMode = LauncherMode.AUTO,
    executable: str | None = None,
    which_lookup: Callable[[str], str | None] = shutil.which,
) -> ResolvedServerCommand:
    """Resolves a shell-independent command and argument tuple for slipbox-mcp."""
    vault_str = str(vault_root.resolve())
    # Preserve venv symlinks via os.path.abspath so Python keeps pyvenv.cfg discovery intact.
    abs_executable = os.path.abspath(executable or sys.executable)

    if launcher == LauncherMode.PYTHON:
        return _build_python_command(abs_executable=abs_executable, vault_str=vault_str)

    if launcher == LauncherMode.BINARY:
        return _build_binary_command(
            abs_executable=abs_executable,
            vault_str=vault_str,
            which_lookup=which_lookup,
        )

    if launcher == LauncherMode.UVX:
        return _build_uvx_command(vault_str=vault_str, which_lookup=which_lookup, warnings=())

    return _resolve_auto_command(
        abs_executable=abs_executable,
        vault_str=vault_str,
        which_lookup=which_lookup,
    )


def build_server_entry(
    client_spec: ClientSpec,
    server_command: ResolvedServerCommand,
) -> dict[str, object]:
    """Builds the JSON object for a single server entry matching client_spec."""
    entry: dict[str, object] = {}

    if client_spec.include_stdio_type:
        entry["type"] = "stdio"

    entry["command"] = server_command.command
    entry["args"] = list(server_command.args)

    return entry


def plan_mcp_config_merge(
    request: McpConfigureRequest,
    server_command: ResolvedServerCommand,
    platform_name: str | None = None,
    home_dir: Path | None = None,
    appdata_dir: Path | None = None,
) -> McpConfigMergePlan:
    """Reads any existing client JSON fail-closed and produces a non-destructive merge plan."""
    client_spec = get_client_spec(client_id=request.client_id)
    config_path = _resolve_target_config_path(
        request=request,
        platform_name=platform_name,
        home_dir=home_dir,
        appdata_dir=appdata_dir,
    )

    file_exists = config_path.exists()
    existing_doc = _load_existing_json_object(config_path=config_path) if file_exists else {}
    desired_entry = build_server_entry(client_spec=client_spec, server_command=server_command)
    merged_doc, is_changed = _merge_server_entry(
        existing_doc=existing_doc,
        root_key=client_spec.mcp_root_key,
        server_name=request.server_name,
        desired_entry=desired_entry,
        config_path=config_path,
    )

    return McpConfigMergePlan(
        client_id=request.client_id,
        config_path=config_path,
        root_key=client_spec.mcp_root_key,
        server_name=request.server_name,
        server_entry=desired_entry,
        merged_document=merged_doc,
        is_changed=is_changed,
        file_exists=file_exists,
        warnings=server_command.warnings,
    )


def write_mcp_config(
    plan: McpConfigMergePlan,
    backup_policy: BackupPolicy = BackupPolicy.TIMESTAMPED,
    timestamp: datetime | None = None,
) -> McpConfigWriteResult:
    """Atomically writes a merged MCP client configuration with optional collision-free backup."""
    if not plan.is_changed and plan.file_exists:
        return McpConfigWriteResult(
            client_id=plan.client_id,
            config_path=plan.config_path,
            server_name=plan.server_name,
            is_changed=False,
            backup_path=None,
            warnings=plan.warnings,
        )

    backup_path_str = _create_config_backup_if_needed(
        plan=plan,
        backup_policy=backup_policy,
        timestamp=timestamp,
    )
    rendered = json.dumps(plan.merged_document, indent=2, ensure_ascii=False) + "\n"
    atomic_write(target_path=plan.config_path, content=rendered)

    return McpConfigWriteResult(
        client_id=plan.client_id,
        config_path=plan.config_path,
        server_name=plan.server_name,
        is_changed=True,
        backup_path=backup_path_str,
        warnings=plan.warnings,
    )


def _resolve_auto_command(
    abs_executable: str,
    vault_str: str,
    which_lookup: Callable[[str], str | None],
) -> ResolvedServerCommand:
    if _is_ephemeral_uvx_executable(executable_path=abs_executable):
        warning = "Detected ephemeral uvx cache environment; configuring uvx launcher instead of temporary Python path. For faster offline startup, install persistently with 'uv tool install slipbox-mcp-server'."
        return _build_uvx_command(
            vault_str=vault_str,
            which_lookup=which_lookup,
            warnings=(warning,),
        )

    return _build_python_command(abs_executable=abs_executable, vault_str=vault_str)


def _is_ephemeral_uvx_executable(executable_path: str) -> bool:
    normalized = executable_path.lower()

    return any(marker in normalized for marker in UVX_EPHEMERAL_MARKERS)


def _build_python_command(abs_executable: str, vault_str: str) -> ResolvedServerCommand:
    return ResolvedServerCommand(
        command=abs_executable,
        args=("-m", "slipbox", "--path", vault_str),
        launcher_used=LauncherMode.PYTHON,
    )


def _build_binary_command(
    abs_executable: str,
    vault_str: str,
    which_lookup: Callable[[str], str | None],
) -> ResolvedServerCommand:
    bin_dir = Path(abs_executable).parent
    for candidate_name in (MCP_CONSOLE_SCRIPT_NAME, f"{MCP_CONSOLE_SCRIPT_NAME}.exe"):
        candidate = bin_dir / candidate_name
        if candidate.exists():
            return ResolvedServerCommand(
                command=str(candidate),
                args=("--path", vault_str),
                launcher_used=LauncherMode.BINARY,
            )

    found = which_lookup(MCP_CONSOLE_SCRIPT_NAME)
    if found is not None:
        return ResolvedServerCommand(
            command=os.path.abspath(found),
            args=("--path", vault_str),
            launcher_used=LauncherMode.BINARY,
        )

    raise McpConfigurationError(
        operation="resolve_binary_launcher",
        target_path=None,
        message=f"Executable '{MCP_CONSOLE_SCRIPT_NAME}' was not found beside '{abs_executable}' or in PATH.",
        actionable_hint="Use '--launcher auto' (Python module invocation) or reinstall slipbox-mcp-server.",
    )


def _build_uvx_command(
    vault_str: str,
    which_lookup: Callable[[str], str | None],
    warnings: tuple[str, ...],
) -> ResolvedServerCommand:
    uvx_path = which_lookup(UVX_BINARY_NAME)

    if uvx_path is None:
        raise McpConfigurationError(
            operation="resolve_uvx_launcher",
            target_path=None,
            message="Executable 'uvx' was not found in PATH.",
            actionable_hint="Install uv/uvx or run with '--launcher python' from a persistent virtual environment.",
        )

    return ResolvedServerCommand(
        command=os.path.abspath(uvx_path),
        args=("--from", UVX_PACKAGE_NAME, MCP_CONSOLE_SCRIPT_NAME, "--path", vault_str),
        launcher_used=LauncherMode.UVX,
        warnings=warnings,
    )


def _resolve_target_config_path(
    request: McpConfigureRequest,
    platform_name: str | None,
    home_dir: Path | None,
    appdata_dir: Path | None,
) -> Path:
    if request.config_path_override is not None:
        return request.config_path_override.expanduser().resolve()

    try:
        return resolve_mcp_config_path(
            client_id=request.client_id,
            scope=request.scope,
            vault_root=request.vault_root,
            platform_name=platform_name,
            home_dir=home_dir,
            appdata_dir=appdata_dir,
        )
    except ValueError as exc:
        raise McpConfigurationError(
            operation="resolve_config_path",
            target_path=None,
            message=str(exc),
            actionable_hint="Use '--scope global' or pass '--config-path' explicitly.",
        ) from exc


def _load_existing_json_object(config_path: Path) -> dict[str, object]:
    try:
        parsed = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise McpConfigurationError(
            operation="read_client_config",
            target_path=config_path,
            message=f"Existing MCP config '{config_path}' is not valid JSON: {exc}",
            actionable_hint="Fix the JSON syntax error in the client config file before re-running 'slipbox-cli mcp configure'.",
        ) from exc

    if not isinstance(parsed, dict):
        raise McpConfigurationError(
            operation="validate_client_config",
            target_path=config_path,
            message=f"Existing MCP config '{config_path}' must have a JSON object at top level.",
            actionable_hint="Ensure the file root is a JSON object ({...}) before re-running.",
        )

    return parsed


def _merge_server_entry(
    existing_doc: dict[str, object],
    root_key: str,
    server_name: str,
    desired_entry: dict[str, object],
    config_path: Path,
) -> tuple[dict[str, object], bool]:
    merged_doc = dict(existing_doc)
    existing_servers = merged_doc.get(root_key)

    if existing_servers is None:
        servers_map: dict[str, object] = {}
    elif isinstance(existing_servers, dict):
        servers_map = dict(existing_servers)
    else:
        raise McpConfigurationError(
            operation="merge_client_config",
            target_path=config_path,
            message=f"Key '{root_key}' in '{config_path}' must be a JSON object.",
            actionable_hint=f"Fix the '{root_key}' section in '{config_path}' before re-running.",
        )

    if servers_map.get(server_name) == desired_entry:
        return merged_doc, False

    servers_map[server_name] = desired_entry
    merged_doc[root_key] = servers_map

    return merged_doc, True


def _create_config_backup_if_needed(
    plan: McpConfigMergePlan,
    backup_policy: BackupPolicy,
    timestamp: datetime | None,
) -> str | None:
    if not plan.file_exists or backup_policy == BackupPolicy.DISABLED:
        return None

    backup_path = allocate_backup_path(target_path=plan.config_path, timestamp=timestamp)
    original_content = plan.config_path.read_text(encoding="utf-8")
    atomic_write(target_path=backup_path, content=original_content)

    return str(backup_path)
