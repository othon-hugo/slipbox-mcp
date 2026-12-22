"""Packaged vault-kit asset discovery, hashing, and frontmatter stripping."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import StrEnum
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from typing import Final

PACKAGED_ASSETS_SUBPATH: Final[tuple[str, ...]] = ("_assets", "vault_kit")
DEV_REPO_KIT_DIRNAME: Final[str] = "vault-kit"
AGENTS_TEMPLATE_FILENAME: Final[str] = "AGENTS.template.md"
FRONTMATTER_DELIMITER: Final[str] = "---"

__all__ = [
    "AGENTS_TEMPLATE_FILENAME",
    "AssetCategory",
    "KitAsset",
    "KitAssetLoadError",
    "VaultKitAssetLoader",
    "strip_yaml_frontmatter",
]


class AssetCategory(StrEnum):
    """Logical classification of distributable vault-kit files."""

    TEMPLATE = "template"
    AGENT = "agent"
    RULE = "rule"
    SKILL = "skill"
    WORKFLOW = "workflow"


class KitAssetLoadError(RuntimeError):
    """Raised when packaged vault-kit assets cannot be located or read."""

    def __init__(self, message: str, actionable_hint: str) -> None:
        super().__init__(message)
        self.message = message
        self.actionable_hint = actionable_hint


@dataclass(frozen=True)
class KitAsset:
    """Immutable representation of a single distributable vault-kit file."""

    logical_path: str
    category: AssetCategory
    content: str
    sha256: str


class VaultKitAssetLoader:
    """Loads distributable vault-kit assets from package resources or dev repo root."""

    def __init__(self, root_override: Path | None = None) -> None:
        self._root_override = root_override

    def list_assets(self) -> tuple[KitAsset, ...]:
        """Loads all vault-kit assets ordered deterministically by logical path."""
        root = self._resolve_assets_root()
        collected = _collect_traversable_assets(root=root, prefix="")

        if not collected:
            raise KitAssetLoadError(
                message="Packaged vault-kit catalog is empty.",
                actionable_hint="Reinstall slipbox-mcp-server or verify that vault-kit files are present.",
            )

        collected.sort(key=lambda item: item.logical_path)

        return tuple(collected)

    def get_workflow_body(self, workflow_name: str) -> str:
        """Returns a workflow markdown body with YAML frontmatter stripped."""
        target_path = f"workflows/{workflow_name}.md"
        for asset in self.list_assets():
            if asset.logical_path == target_path:
                return strip_yaml_frontmatter(content=asset.content)

        raise KitAssetLoadError(
            message=f"Workflow asset '{target_path}' was not found in vault-kit.",
            actionable_hint="Run 'slipbox-cli kit list' to inspect available packaged assets.",
        )

    def _resolve_assets_root(self) -> Traversable:
        if self._root_override is not None:
            return self._validate_override_root(path=self._root_override)

        packaged = _locate_packaged_root()
        if packaged is not None:
            return packaged

        dev_root = _locate_dev_repo_root()
        if dev_root is not None:
            return dev_root

        raise KitAssetLoadError(
            message="Unable to locate packaged vault-kit assets in installation or repository root.",
            actionable_hint="Reinstall slipbox-mcp-server from a wheel or sdist that includes vault-kit.",
        )

    def _validate_override_root(self, path: Path) -> Path:
        if not path.exists() or not path.is_dir():
            raise KitAssetLoadError(
                message=f"Vault-kit asset root '{path}' does not exist or is not a directory.",
                actionable_hint="Provide a valid directory containing vault-kit assets.",
            )

        return path


def strip_yaml_frontmatter(content: str) -> str:
    """Strips a leading YAML frontmatter block from markdown text if present."""
    normalized = content.replace("\r\n", "\n")

    if not normalized.startswith(f"{FRONTMATTER_DELIMITER}\n"):
        return normalized.strip()

    lines = normalized.split("\n")
    closing_index = _find_frontmatter_closing_line(lines=lines)

    if closing_index is None:
        return normalized.strip()

    body = "\n".join(lines[closing_index + 1 :])

    return body.lstrip("\n").rstrip()


def _locate_packaged_root() -> Traversable | None:
    try:
        candidate = files("slipbox")
        for segment in PACKAGED_ASSETS_SUBPATH:
            candidate = candidate.joinpath(segment)

        if candidate.is_dir():
            return candidate
    except (FileNotFoundError, ModuleNotFoundError):
        return None

    return None


def _locate_dev_repo_root() -> Path | None:
    # Loader lives at src/slipbox/infrastructure/assets/loader.py -> repo root is 5 parents up.
    repo_root = Path(__file__).resolve().parents[4]
    candidate = repo_root / DEV_REPO_KIT_DIRNAME

    if candidate.is_dir():
        return candidate

    return None


def _collect_traversable_assets(root: Traversable, prefix: str) -> list[KitAsset]:
    assets: list[KitAsset] = []

    for child in root.iterdir():
        rel_path = f"{prefix}/{child.name}" if prefix else child.name

        if child.is_dir():
            assets.extend(_collect_traversable_assets(root=child, prefix=rel_path))
            continue

        if child.is_file():
            assets.append(_build_kit_asset(logical_path=rel_path, node=child))

    return assets


def _build_kit_asset(logical_path: str, node: Traversable) -> KitAsset:
    content = node.read_text(encoding="utf-8")
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    category = _classify_asset_category(logical_path=logical_path)

    return KitAsset(
        logical_path=logical_path,
        category=category,
        content=content,
        sha256=digest,
    )


def _classify_asset_category(logical_path: str) -> AssetCategory:
    if logical_path == AGENTS_TEMPLATE_FILENAME:
        return AssetCategory.TEMPLATE

    top_dir = logical_path.split("/", maxsplit=1)[0]
    category_map: dict[str, AssetCategory] = {
        "agents": AssetCategory.AGENT,
        "rules": AssetCategory.RULE,
        "skills": AssetCategory.SKILL,
        "workflows": AssetCategory.WORKFLOW,
    }

    if top_dir in category_map:
        return category_map[top_dir]

    raise KitAssetLoadError(
        message=f"Unrecognized vault-kit asset path '{logical_path}'.",
        actionable_hint="Keep vault-kit files under agents/, rules/, skills/, workflows/, or AGENTS.template.md.",
    )


def _find_frontmatter_closing_line(lines: list[str]) -> int | None:
    for idx in range(1, len(lines)):
        if lines[idx].strip() == FRONTMATTER_DELIMITER:
            return idx

    return None
