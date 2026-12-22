"""Packaged vault-kit asset loaders and metadata helpers."""

from __future__ import annotations

from slipbox.infrastructure.assets.loader import (
    AssetCategory,
    KitAsset,
    KitAssetLoadError,
    VaultKitAssetLoader,
    strip_yaml_frontmatter,
)

__all__ = [
    "AssetCategory",
    "KitAsset",
    "KitAssetLoadError",
    "VaultKitAssetLoader",
    "strip_yaml_frontmatter",
]
