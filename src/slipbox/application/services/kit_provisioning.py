"""Idempotent, fail-closed provisioning and status inspection for vault-kit assets."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Final, Protocol

from slipbox import __version__
from slipbox.application.services.mcp_config import (
    DEFAULT_SERVER_NAME,
    SERVER_NAME_PATTERN,
)
from slipbox.infrastructure.assets.loader import (
    AGENTS_TEMPLATE_FILENAME,
    AssetCategory,
    KitAsset,
)
from slipbox.infrastructure.clients.registry import ClientId
from slipbox.infrastructure.filesystem.atomic_io import (
    MultiFileAtomicContext,
    allocate_backup_path,
    atomic_write,
    safe_resolve_relative_path,
)

MANIFEST_SCHEMA_VERSION: Final[int] = 1
DEFAULT_VAULT_DOMAIN: Final[str] = "this vault's configured knowledge domain"
TEMPLATE_TOKEN_PATTERN: Final[re.Pattern[str]] = re.compile(r"\{\{([A-Z0-9_]+)\}\}")
TOKEN_MCP_SERVER_NAME: Final[str] = "MCP_SERVER_NAME"
TOKEN_VAULT_DOMAIN: Final[str] = "VAULT_DOMAIN"
VAULT_AGENTS_PREFIX: Final[str] = ".agents"
VAULT_AGENTS_MD_FILENAME: Final[str] = "AGENTS.md"
VAULT_MANIFEST_RELATIVE_PATH: Final[str] = ".agents/.slipbox-manifest.json"
GLOBAL_MANIFEST_RELATIVE_PATH: Final[str] = ".slipbox-kit-manifest.json"
VAULT_DEFAULT_CATEGORIES: Final[tuple[AssetCategory, ...]] = (
    AssetCategory.TEMPLATE,
    AssetCategory.AGENT,
    AssetCategory.RULE,
    AssetCategory.SKILL,
    AssetCategory.WORKFLOW,
)

__all__ = [
    "AssetCatalogPort",
    "ConflictPolicy",
    "DEFAULT_VAULT_DOMAIN",
    "FileAction",
    "GLOBAL_MANIFEST_RELATIVE_PATH",
    "InstallScope",
    "KitInstallRequest",
    "KitManifest",
    "KitProvisionPlan",
    "KitProvisionResult",
    "KitProvisioningError",
    "KitRenderContext",
    "KitStatusReport",
    "MANIFEST_SCHEMA_VERSION",
    "PlannedFileOp",
    "VAULT_DEFAULT_CATEGORIES",
    "VAULT_MANIFEST_RELATIVE_PATH",
    "apply_kit_plan",
    "inspect_kit_status",
    "plan_kit_install",
    "render_kit_template",
]


class AssetCatalogPort(Protocol):
    """Port for reading packaged distributable vault-kit assets."""

    def list_assets(self) -> tuple[KitAsset, ...]:
        """Returns all packaged assets ordered deterministically."""
        ...


class InstallScope(StrEnum):
    """Target lifecycle scope for vault-kit materialization."""

    VAULT = "vault"
    GLOBAL = "global"


class ConflictPolicy(StrEnum):
    """Behavior when a destination file diverges from the managed manifest."""

    SKIP_WITH_WARNING = "skip_with_warning"
    OVERWRITE_WITH_BACKUP = "overwrite_with_backup"


class FileAction(StrEnum):
    """Planned filesystem action for a single kit asset."""

    CREATE = "create"
    UPDATE = "update"
    UNCHANGED = "unchanged"
    CONFLICT_SKIP = "conflict_skip"
    OVERWRITE_FORCED = "overwrite_forced"


class KitProvisioningError(RuntimeError):
    """Actionable error raised when kit provisioning fails closed."""

    def __init__(self, operation: str, target_path: Path, message: str, actionable_hint: str) -> None:
        super().__init__(message)
        self.operation = operation
        self.target_path = target_path
        self.message = message
        self.actionable_hint = actionable_hint


@dataclass(frozen=True)
class KitRenderContext:
    """Vault-specific binding parameters rendered into AGENTS.template.md."""

    server_name: str = DEFAULT_SERVER_NAME
    vault_domain: str | None = None

    def __post_init__(self) -> None:
        if not SERVER_NAME_PATTERN.match(self.server_name):
            raise ValueError(f"Invalid MCP server name '{self.server_name}'. Use 1-64 characters starting with alphanumeric and containing only letters, digits, '.', '_', or '-'.")

        if self.vault_domain is not None:
            cleaned = self.vault_domain.strip()
            object.__setattr__(self, "vault_domain", cleaned or None)

    @property
    def effective_domain(self) -> str:
        """Returns the configured domain or the neutral default description."""
        return self.vault_domain or DEFAULT_VAULT_DOMAIN

    def to_dict(self) -> dict[str, str | None]:
        """Serializes render context into a JSON-compatible mapping."""
        return {
            "server_name": self.server_name,
            "vault_domain": self.vault_domain,
        }


@dataclass(frozen=True)
class KitInstallRequest:
    """Immutable parameter struct describing a kit provisioning or status request."""

    target_root: Path
    scope: InstallScope
    categories: tuple[AssetCategory, ...]
    conflict_policy: ConflictPolicy = ConflictPolicy.SKIP_WITH_WARNING
    client_id: ClientId | None = None
    render_context: KitRenderContext | None = None

    def __post_init__(self) -> None:
        if self.scope == InstallScope.GLOBAL and self.client_id is None:
            raise ValueError("KitInstallRequest: 'client_id' is required for global scope.")

        if self.scope == InstallScope.GLOBAL and self.render_context is not None:
            raise ValueError("KitInstallRequest: 'render_context' is only supported for vault scope.")

        object.__setattr__(self, "target_root", self.target_root.resolve())

    @property
    def manifest_relative_path(self) -> str:
        """Relative path to the managed manifest inside target_root."""
        if self.scope == InstallScope.VAULT:
            return VAULT_MANIFEST_RELATIVE_PATH

        return GLOBAL_MANIFEST_RELATIVE_PATH


@dataclass(frozen=True)
class KitManifest:
    """Immutable snapshot of package-managed files and their SHA-256 digests."""

    schema_version: int
    package_version: str
    files: dict[str, str]
    render_context: KitRenderContext | None = None


@dataclass(frozen=True)
class PlannedFileOp:
    """Single planned file operation in a kit provisioning plan."""

    logical_path: str
    destination_relative_path: str
    destination_path: Path
    action: FileAction
    content: str
    sha256: str
    warning: str | None = None


@dataclass(frozen=True)
class KitProvisionPlan:
    """Pure, read-only execution plan produced before mutating disk."""

    target_root: Path
    scope: InstallScope
    manifest_path: Path
    operations: tuple[PlannedFileOp, ...]
    existing_manifest_files: dict[str, str]
    warnings: tuple[str, ...]
    render_context: KitRenderContext | None = None

    @property
    def has_mutations(self) -> bool:
        """Returns True if applying this plan writes at least one file."""
        return any(op.action in {FileAction.CREATE, FileAction.UPDATE, FileAction.OVERWRITE_FORCED} for op in self.operations)


@dataclass(frozen=True)
class KitProvisionResult:
    """Outcome summary returned after applying a KitProvisionPlan."""

    target_root: Path
    manifest_path: Path
    created: tuple[str, ...]
    updated: tuple[str, ...]
    unchanged: tuple[str, ...]
    skipped_conflicts: tuple[str, ...]
    overwritten: tuple[str, ...]
    backups_created: tuple[str, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class KitStatusReport:
    """Read-only inspection summary comparing installed files against the packaged kit."""

    target_root: Path
    manifest_present: bool
    installed_version: str | None
    current_version: str
    up_to_date: tuple[str, ...]
    outdated: tuple[str, ...]
    missing: tuple[str, ...]
    customized: tuple[str, ...]
    orphaned_manifest_entries: tuple[str, ...]
    render_context: KitRenderContext | None = None


def render_kit_template(content: str, context: KitRenderContext) -> str:
    """Renders vault-specific template placeholders fail-closed."""
    tokens: dict[str, str] = {
        TOKEN_MCP_SERVER_NAME: context.server_name,
        TOKEN_VAULT_DOMAIN: context.effective_domain,
    }

    def _replace(match: re.Match[str]) -> str:
        token_name = match.group(1)
        if token_name not in tokens:
            raise KitProvisioningError(
                operation="render_template",
                target_path=Path(AGENTS_TEMPLATE_FILENAME),
                message=f"Unknown template placeholder '{{{{{token_name}}}}}' in '{AGENTS_TEMPLATE_FILENAME}'.",
                actionable_hint="Use only supported placeholders: {{MCP_SERVER_NAME}} and {{VAULT_DOMAIN}}.",
            )

        return tokens[token_name]

    return TEMPLATE_TOKEN_PATTERN.sub(_replace, content)


def plan_kit_install(
    request: KitInstallRequest,
    catalog: AssetCatalogPort,
) -> KitProvisionPlan:
    """Computes an idempotent, pure provisioning plan without writing to disk."""
    if catalog is None:
        raise TypeError("plan_kit_install: 'catalog' cannot be None.")

    manifest_path = safe_resolve_relative_path(
        vault_root=request.target_root,
        relative_path=request.manifest_relative_path,
    )
    manifest = _load_manifest_or_none(manifest_path=manifest_path)
    manifest_files = dict(manifest.files) if manifest is not None else {}
    effective_context = _resolve_effective_render_context(request=request, manifest=manifest)

    selected_assets = [asset for asset in catalog.list_assets() if asset.category in request.categories]
    operations: list[PlannedFileOp] = []
    warnings: list[str] = []

    for asset in selected_assets:
        op = _plan_single_asset(
            asset=asset,
            request=request,
            manifest_files=manifest_files,
            render_context=effective_context,
        )
        operations.append(op)

        if op.warning is not None:
            warnings.append(op.warning)

    return KitProvisionPlan(
        target_root=request.target_root,
        scope=request.scope,
        manifest_path=manifest_path,
        operations=tuple(operations),
        existing_manifest_files=manifest_files,
        warnings=tuple(warnings),
        render_context=effective_context,
    )


def apply_kit_plan(
    plan: KitProvisionPlan,
    timestamp: datetime | None = None,
) -> KitProvisionResult:
    """Applies a KitProvisionPlan atomically with collision-free backups and rollback."""
    backups = _create_forced_overwrite_backups(plan=plan, timestamp=timestamp)
    updated_manifest_files = dict(plan.existing_manifest_files)

    if plan.has_mutations or not plan.manifest_path.exists():
        _write_plan_atomically(
            plan=plan,
            updated_manifest_files=updated_manifest_files,
        )

    return _build_provision_result(plan=plan, backups=backups)


def inspect_kit_status(
    request: KitInstallRequest,
    catalog: AssetCatalogPort,
) -> KitStatusReport:
    """Inspects installed files against the packaged kit without modifying disk."""
    manifest_path = safe_resolve_relative_path(
        vault_root=request.target_root,
        relative_path=request.manifest_relative_path,
    )
    manifest = _load_manifest_or_none(manifest_path=manifest_path)
    plan = plan_kit_install(request=request, catalog=catalog)

    expected_paths = {op.destination_relative_path for op in plan.operations}
    manifest_keys = set(manifest.files.keys()) if manifest is not None else set()
    orphans = tuple(sorted(manifest_keys - expected_paths))

    return KitStatusReport(
        target_root=request.target_root,
        manifest_present=manifest is not None,
        installed_version=manifest.package_version if manifest is not None else None,
        current_version=__version__,
        up_to_date=_collect_paths_by_action(operations=plan.operations, action=FileAction.UNCHANGED),
        outdated=_collect_paths_by_action(operations=plan.operations, action=FileAction.UPDATE),
        missing=_collect_paths_by_action(operations=plan.operations, action=FileAction.CREATE),
        customized=_collect_paths_by_action(operations=plan.operations, action=FileAction.CONFLICT_SKIP),
        orphaned_manifest_entries=orphans,
        render_context=plan.render_context,
    )


def _load_manifest_or_none(manifest_path: Path) -> KitManifest | None:
    if not manifest_path.exists():
        return None

    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise KitProvisioningError(
            operation="load_manifest",
            target_path=manifest_path,
            message=f"Manifest file '{manifest_path}' is corrupted or unreadable: {exc}",
            actionable_hint="Inspect or remove the corrupted manifest file before re-running kit install.",
        ) from exc

    return _parse_manifest_dict(raw=raw, manifest_path=manifest_path)


def _parse_manifest_dict(raw: object, manifest_path: Path) -> KitManifest:
    if not isinstance(raw, dict):
        raise KitProvisioningError(
            operation="parse_manifest",
            target_path=manifest_path,
            message=f"Manifest file '{manifest_path}' must contain a JSON object.",
            actionable_hint="Fix or delete the invalid manifest file before re-running kit install.",
        )

    schema_version = raw.get("schema_version")
    package_version = raw.get("package_version")
    files_obj = raw.get("files")

    if schema_version != MANIFEST_SCHEMA_VERSION or not isinstance(package_version, str) or not isinstance(files_obj, dict):
        raise KitProvisioningError(
            operation="parse_manifest",
            target_path=manifest_path,
            message=f"Manifest file '{manifest_path}' has an unsupported schema version or invalid fields.",
            actionable_hint="Remove the incompatible manifest file or upgrade slipbox-mcp-server.",
        )

    validated_files = _validate_manifest_file_map(files_obj=files_obj, manifest_path=manifest_path)
    parsed_context = _parse_manifest_render_context(
        raw_context=raw.get("render_context"),
        manifest_path=manifest_path,
    )

    return KitManifest(
        schema_version=schema_version,
        package_version=package_version,
        files=validated_files,
        render_context=parsed_context,
    )


def _parse_manifest_render_context(
    raw_context: object,
    manifest_path: Path,
) -> KitRenderContext | None:
    if raw_context is None:
        return None

    if not isinstance(raw_context, dict):
        raise KitProvisioningError(
            operation="parse_manifest",
            target_path=manifest_path,
            message=f"Manifest file '{manifest_path}' has an invalid 'render_context' object.",
            actionable_hint="Fix or remove the corrupted manifest file before re-running kit install.",
        )

    server_name = raw_context.get("server_name")
    vault_domain = raw_context.get("vault_domain")

    if not isinstance(server_name, str) or (vault_domain is not None and not isinstance(vault_domain, str)):
        raise KitProvisioningError(
            operation="parse_manifest",
            target_path=manifest_path,
            message=f"Manifest file '{manifest_path}' has invalid 'render_context' field types.",
            actionable_hint="Fix or remove the corrupted manifest file before re-running kit install.",
        )

    try:
        return KitRenderContext(server_name=server_name, vault_domain=vault_domain)
    except ValueError as exc:
        raise KitProvisioningError(
            operation="parse_manifest",
            target_path=manifest_path,
            message=f"Manifest file '{manifest_path}' contains invalid render_context values: {exc}",
            actionable_hint="Fix or remove the corrupted manifest file before re-running kit install.",
        ) from exc


def _resolve_effective_render_context(
    request: KitInstallRequest,
    manifest: KitManifest | None,
) -> KitRenderContext | None:
    if request.scope == InstallScope.GLOBAL:
        return None

    if request.render_context is not None:
        return request.render_context

    if manifest is not None and manifest.render_context is not None:
        return manifest.render_context

    return KitRenderContext()


def _validate_manifest_file_map(files_obj: dict[object, object], manifest_path: Path) -> dict[str, str]:
    validated: dict[str, str] = {}

    for key, value in files_obj.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise KitProvisioningError(
                operation="parse_manifest",
                target_path=manifest_path,
                message=f"Manifest file '{manifest_path}' contains non-string file entries.",
                actionable_hint="Inspect or remove the corrupted manifest file before re-running kit install.",
            )
        validated[key] = value

    return validated


def _plan_single_asset(
    asset: KitAsset,
    request: KitInstallRequest,
    manifest_files: dict[str, str],
    render_context: KitRenderContext | None,
) -> PlannedFileOp:
    dest_rel = _resolve_destination_relative_path(asset=asset, scope=request.scope)
    dest_path = safe_resolve_relative_path(vault_root=request.target_root, relative_path=dest_rel)
    materialized_content, materialized_sha256 = _materialize_asset_content(
        asset=asset,
        render_context=render_context,
    )
    action, warning = _decide_file_action(
        dest_rel=dest_rel,
        dest_path=dest_path,
        asset_sha256=materialized_sha256,
        manifest_files=manifest_files,
        conflict_policy=request.conflict_policy,
    )

    return PlannedFileOp(
        logical_path=asset.logical_path,
        destination_relative_path=dest_rel,
        destination_path=dest_path,
        action=action,
        content=materialized_content,
        sha256=materialized_sha256,
        warning=warning,
    )


def _materialize_asset_content(
    asset: KitAsset,
    render_context: KitRenderContext | None,
) -> tuple[str, str]:
    if asset.category != AssetCategory.TEMPLATE or render_context is None:
        return asset.content, asset.sha256

    rendered = render_kit_template(content=asset.content, context=render_context)
    digest = hashlib.sha256(rendered.encode("utf-8")).hexdigest()

    return rendered, digest


def _resolve_destination_relative_path(asset: KitAsset, scope: InstallScope) -> str:
    if scope == InstallScope.GLOBAL:
        return asset.logical_path

    if asset.logical_path == AGENTS_TEMPLATE_FILENAME:
        return VAULT_AGENTS_MD_FILENAME

    return f"{VAULT_AGENTS_PREFIX}/{asset.logical_path}"


def _decide_file_action(
    dest_rel: str,
    dest_path: Path,
    asset_sha256: str,
    manifest_files: dict[str, str],
    conflict_policy: ConflictPolicy,
) -> tuple[FileAction, str | None]:
    if not dest_path.exists():
        return FileAction.CREATE, None

    current_digest = _hash_file_utf8(path=dest_path)

    if current_digest == asset_sha256:
        return FileAction.UNCHANGED, None

    if manifest_files.get(dest_rel) == current_digest:
        return FileAction.UPDATE, None

    if conflict_policy == ConflictPolicy.OVERWRITE_WITH_BACKUP:
        return FileAction.OVERWRITE_FORCED, None

    warning = f"Skipped customized file '{dest_rel}' (differs from managed manifest). Re-run with --force to overwrite with a timestamped backup."

    return FileAction.CONFLICT_SKIP, warning


def _hash_file_utf8(path: Path) -> str:
    content = path.read_text(encoding="utf-8")

    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _create_forced_overwrite_backups(
    plan: KitProvisionPlan,
    timestamp: datetime | None,
) -> tuple[str, ...]:
    backups: list[str] = []

    for op in plan.operations:
        if op.action != FileAction.OVERWRITE_FORCED:
            continue

        backup_path = allocate_backup_path(target_path=op.destination_path, timestamp=timestamp)
        original_content = op.destination_path.read_text(encoding="utf-8")
        atomic_write(target_path=backup_path, content=original_content)
        backups.append(str(backup_path))

    return tuple(backups)


def _write_plan_atomically(
    plan: KitProvisionPlan,
    updated_manifest_files: dict[str, str],
) -> None:
    writable_actions = {FileAction.CREATE, FileAction.UPDATE, FileAction.OVERWRITE_FORCED}

    with MultiFileAtomicContext() as atomic_ctx:
        for op in plan.operations:
            if op.action in writable_actions:
                atomic_ctx.write(target_path=op.destination_path, content=op.content)
                updated_manifest_files[op.destination_relative_path] = op.sha256
            elif op.action == FileAction.UNCHANGED:
                updated_manifest_files[op.destination_relative_path] = op.sha256

        manifest_payload: dict[str, object] = {
            "schema_version": MANIFEST_SCHEMA_VERSION,
            "package_version": __version__,
            "files": dict(sorted(updated_manifest_files.items())),
        }
        if plan.render_context is not None:
            manifest_payload["render_context"] = plan.render_context.to_dict()
        manifest_text = json.dumps(manifest_payload, indent=2, ensure_ascii=False) + "\n"
        atomic_ctx.write(target_path=plan.manifest_path, content=manifest_text)


def _build_provision_result(
    plan: KitProvisionPlan,
    backups: tuple[str, ...],
) -> KitProvisionResult:
    return KitProvisionResult(
        target_root=plan.target_root,
        manifest_path=plan.manifest_path,
        created=_collect_paths_by_action(operations=plan.operations, action=FileAction.CREATE),
        updated=_collect_paths_by_action(operations=plan.operations, action=FileAction.UPDATE),
        unchanged=_collect_paths_by_action(operations=plan.operations, action=FileAction.UNCHANGED),
        skipped_conflicts=_collect_paths_by_action(operations=plan.operations, action=FileAction.CONFLICT_SKIP),
        overwritten=_collect_paths_by_action(operations=plan.operations, action=FileAction.OVERWRITE_FORCED),
        backups_created=backups,
        warnings=plan.warnings,
    )


def _collect_paths_by_action(
    operations: tuple[PlannedFileOp, ...],
    action: FileAction,
) -> tuple[str, ...]:
    return tuple(op.destination_relative_path for op in operations if op.action == action)
