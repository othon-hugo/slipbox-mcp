"""Normalization service for note formatting and whitespace cleanup."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Any

from slipbox.application.dtos import ToolResult, resolve_note_identifier
from slipbox.domain.models import Note, NoteBody, NoteMetadata
from slipbox.domain.policies import NoInlineLinksInBodyRule, PolicyContext
from slipbox.domain.value_objects import NoteAbstract, Slug
from slipbox.infrastructure.config import SlipboxConfig

if TYPE_CHECKING:
    from slipbox.domain.repositories import NoteRepository
    from slipbox.infrastructure.database.projector import SQLiteEventProjector


class NormalizationService:
    """Standardizes whitespace, frontmatter fields, and prose formatting."""

    def normalize_note(self, note: Note) -> Note:
        """Applies comprehensive normalization to a Note aggregate."""
        normalized_metadata = self.normalize_frontmatter(metadata=note.metadata)
        normalized_body = self.normalize_body(body=note.body)

        return Note(
            metadata=normalized_metadata,
            body=normalized_body,
            slug=note.slug,
            folder=note.folder,
        )

    def normalize_frontmatter(self, metadata: NoteMetadata) -> NoteMetadata:
        """Trims whitespace and deduplicates aliases and tags."""
        clean_title = metadata.title.strip()
        clean_abstract = NoteAbstract(value=metadata.abstract.value.strip()) if metadata.abstract is not None else None

        seen_aliases: set[str] = set()
        clean_aliases: list[str] = []
        for a in metadata.alias:
            stripped = a.strip()
            if stripped and stripped not in seen_aliases:
                seen_aliases.add(stripped)
                clean_aliases.append(stripped)

        seen_tags: set[str] = set()
        clean_tags = []
        for t in metadata.tags:
            if t.value not in seen_tags:
                seen_tags.add(t.value)
                clean_tags.append(t)

        return NoteMetadata(
            id=metadata.id,
            title=clean_title,
            abstract=clean_abstract,
            date=metadata.date,
            language=metadata.language,
            tags=clean_tags,
            alias=clean_aliases,
        )

    def normalize_body(self, body: NoteBody) -> NoteBody:
        """Standardizes body prose whitespace, collapsing excessive linebreaks."""
        clean_h1_title = body.h1_title.strip() if body.h1_title else ""
        clean_h1_subtitle = body.h1_subtitle.strip() if body.h1_subtitle else None

        # Clean prose lines: strip trailing whitespace on each line
        lines = [line.rstrip() for line in body.prose.splitlines()]
        cleaned_prose = "\n".join(lines).strip()
        # Collapse 3 or more consecutive newlines into exactly 2
        cleaned_prose = re.sub(r"\n{3,}", "\n\n", cleaned_prose)

        raw_lines = [line.rstrip() for line in body.raw_text.splitlines()]
        cleaned_raw = "\n".join(raw_lines).strip()
        cleaned_raw = re.sub(r"\n{3,}", "\n\n", cleaned_raw)

        return NoteBody(
            raw_text=cleaned_raw,
            h1_title=clean_h1_title,
            h1_subtitle=clean_h1_subtitle,
            prose=cleaned_prose,
            link_entries=list(body.link_entries),
            glossary_entries=list(body.glossary_entries),
        )


class NormalizeNoteUseCase:
    """Use case for executing normalization on a stored note."""

    def __init__(
        self,
        note_repository: NoteRepository,
        projector: SQLiteEventProjector | None = None,
        normalization_service: NormalizationService | None = None,
    ) -> None:
        self._note_repository = note_repository
        self._projector = projector
        self._service = normalization_service or NormalizationService()
        self._inline_links_rule = NoInlineLinksInBodyRule(advisory_only=True)

    def execute(self, identifier: str) -> ToolResult:
        try:
            note = resolve_note_identifier(
                identifier=identifier,
                repository=self._note_repository,
            )
        except ValueError as exc:
            return ToolResult(
                success=False,
                actionable_hint=str(exc),
            )

        normalized = self._service.normalize_note(note=note)
        self._note_repository.save(note=normalized)
        if self._projector is not None:
            self._projector.project_note(note=normalized)

        inline_violations = self._inline_links_rule.evaluate(
            note=normalized,
            context=PolicyContext(target_folder=normalized.folder),
        )
        warnings = [f"[{v.rule_name}] {v.message}" for v in inline_violations]
        hint = "Links inline detectados no corpo da prosa. normalize_note nao os remove automaticamente; mova-os para %% link-block via add_note_link e mantenha texto simples na prosa." if warnings else None

        return ToolResult(
            success=True,
            data={
                "id": normalized.metadata.id.value,
                "slug": normalized.slug.value,
                "title": normalized.metadata.title,
                "folder": normalized.folder.value,
            },
            warnings=warnings,
            actionable_hint=hint,
        )


class NormalizeVaultFilenamesUseCase:
    """Safely normalizes non-conforming note filenames in the vault, updating wikilinks and canvases."""

    def __init__(
        self,
        config: SlipboxConfig,
        projector: SQLiteEventProjector | None = None,
    ) -> None:
        self._config = config
        self._projector = projector

    def execute(self, dry_run: bool = False) -> ToolResult:
        """Executes vault-wide filename normalization and reference updating."""
        mapping = self._scan_renames()
        if not mapping:
            return ToolResult(
                success=True,
                data={
                    "renamed_count": 0,
                    "canvases_updated_count": 0,
                    "notes_updated_count": 0,
                    "message": "All note filenames already conform to naming convention.",
                },
            )

        self._validate_no_collisions(mapping=mapping)
        if dry_run:
            return ToolResult(
                success=True,
                data={
                    "renamed_count": len(mapping),
                    "dry_run": True,
                    "renames": {str(k.relative_to(self._config.vault_root)): str(v.relative_to(self._config.vault_root)) for k, v in mapping.items()},
                },
            )

        renamed_count = self._execute_renames(mapping=mapping)
        canvases_updated = self._update_canvases(mapping=mapping)
        notes_updated = self._update_wikilinks(mapping=mapping)

        return ToolResult(
            success=True,
            data={
                "renamed_count": renamed_count,
                "canvases_updated_count": canvases_updated,
                "notes_updated_count": notes_updated,
            },
        )

    def _scan_renames(self) -> dict[Path, Path]:
        mapping: dict[Path, Path] = {}
        folders = (self._config.inbox_dir, self._config.notes_dir, self._config.archive_dir)

        for folder in folders:
            self._scan_folder_renames(folder=folder, mapping=mapping)

        return mapping

    def _scan_folder_renames(self, folder: Path, mapping: dict[Path, Path]) -> None:
        if not folder.exists():
            return

        for file_path in folder.glob("*.md"):
            expected_name = self._compute_normalized_filename(file_path=file_path)
            if expected_name != file_path.name:
                mapping[file_path] = file_path.with_name(expected_name)

    def _compute_normalized_filename(self, file_path: Path) -> str:
        stem = file_path.stem
        parts = stem.split(".", 1)
        if len(parts) == 2 and len(parts[0]) == 14 and parts[0].isdigit():
            note_id, raw_slug = parts[0], parts[1]
            norm_slug = Slug.create(raw=raw_slug).value
            return f"{note_id}.{norm_slug}.md"
        return file_path.name

    def _validate_no_collisions(self, mapping: dict[Path, Path]) -> None:
        seen_targets: set[Path] = set()
        for old_path, new_path in mapping.items():
            if new_path in seen_targets:
                raise ValueError(f"Filename collision detected: multiple files target '{new_path.name}'.")
            seen_targets.add(new_path)

            if new_path.exists() and new_path != old_path and new_path not in mapping:
                raise ValueError(f"Target file already exists on disk: '{new_path.name}'.")

    def _execute_renames(self, mapping: dict[Path, Path]) -> int:
        is_git = self._is_git_repository()
        count = 0

        for old_path, new_path in mapping.items():
            self._rename_single_file(old_path=old_path, new_path=new_path, is_git=is_git)
            count += 1

        return count

    def _is_git_repository(self) -> bool:
        try:
            res = subprocess.run(
                ["git", "-C", str(self._config.vault_root), "rev-parse", "--is-inside-work-tree"],
                capture_output=True,
                check=False,
            )
            return res.returncode == 0
        except OSError:
            return False

    def _rename_single_file(self, old_path: Path, new_path: Path, is_git: bool) -> None:
        if is_git:
            try:
                subprocess.run(
                    ["git", "-C", str(self._config.vault_root), "mv", str(old_path), str(new_path)],
                    check=True,
                    capture_output=True,
                )
                return
            except subprocess.CalledProcessError:
                pass

        old_path.rename(new_path)

    def _update_canvases(self, mapping: dict[Path, Path]) -> int:
        maps_dir = self._config.maps_dir
        if not maps_dir.exists():
            return 0

        rel_mapping = {self._to_vault_relative(p): self._to_vault_relative(m) for p, m in mapping.items()}
        file_mapping = {p.name: m.name for p, m in mapping.items()}
        updated = 0

        for canvas_path in maps_dir.glob("*.canvas"):
            if self._update_single_canvas(canvas_path=canvas_path, rel_mapping=rel_mapping, file_mapping=file_mapping):
                updated += 1

        return updated

    def _to_vault_relative(self, path: Path) -> str:
        return str(path.relative_to(self._config.vault_root))

    def _update_single_canvas(self, canvas_path: Path, rel_mapping: dict[str, str], file_mapping: dict[str, str]) -> bool:
        try:
            content = canvas_path.read_text(encoding="utf-8")
            data = json.loads(content)
        except (OSError, json.JSONDecodeError):
            return False

        changed = False
        for node in data.get("nodes", []):
            if "file" in node and self._patch_canvas_node_file(node=node, rel_mapping=rel_mapping, file_mapping=file_mapping):
                changed = True

        if changed:
            canvas_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            return True

        return False

    def _patch_canvas_node_file(self, node: dict[str, Any], rel_mapping: dict[str, str], file_mapping: dict[str, str]) -> bool:
        target = node.get("file", "")
        if target in rel_mapping:
            node["file"] = rel_mapping[target]
            return True
        if target in file_mapping:
            node["file"] = file_mapping[target]
            return True
        return False

    def _update_wikilinks(self, mapping: dict[Path, Path]) -> int:
        stem_mapping = {old.stem: new.stem for old, new in mapping.items()}
        raw_slug_mapping = {old.stem.split(".", 1)[1]: new.stem.split(".", 1)[1] for old, new in mapping.items() if "." in old.stem}
        updated = 0
        folders = (self._config.inbox_dir, self._config.notes_dir, self._config.archive_dir)

        for folder in folders:
            updated += self._update_folder_wikilinks(folder=folder, stem_mapping=stem_mapping, raw_slug_mapping=raw_slug_mapping)

        return updated

    def _update_folder_wikilinks(self, folder: Path, stem_mapping: dict[str, str], raw_slug_mapping: dict[str, str]) -> int:
        if not folder.exists():
            return 0

        updated = 0
        for note_path in folder.glob("*.md"):
            if self._update_single_note_wikilinks(note_path=note_path, stem_mapping=stem_mapping, raw_slug_mapping=raw_slug_mapping):
                updated += 1

        return updated

    def _update_single_note_wikilinks(self, note_path: Path, stem_mapping: dict[str, str], raw_slug_mapping: dict[str, str]) -> bool:
        try:
            content = note_path.read_text(encoding="utf-8")
        except OSError:
            return False

        new_content = self._replace_wikilinks_in_content(content=content, stem_mapping=stem_mapping, raw_slug_mapping=raw_slug_mapping)
        if new_content != content:
            note_path.write_text(new_content, encoding="utf-8")
            return True

        return False

    def _replace_wikilinks_in_content(self, content: str, stem_mapping: dict[str, str], raw_slug_mapping: dict[str, str]) -> str:
        pattern = re.compile(r"\[\[(.*?)\]\]")

        def _sub_repl(match: re.Match[str]) -> str:
            return self._format_wikilink_replacement(inner=match.group(1), stem_mapping=stem_mapping, raw_slug_mapping=raw_slug_mapping)

        return pattern.sub(_sub_repl, content)

    def _format_wikilink_replacement(self, inner: str, stem_mapping: dict[str, str], raw_slug_mapping: dict[str, str]) -> str:
        parts = inner.split("|", 1)
        target = parts[0].strip()
        label_part = f"|{parts[1]}" if len(parts) > 1 else ""

        if target in stem_mapping:
            return f"[[{stem_mapping[target]}{label_part}]]"

        if target in raw_slug_mapping:
            return f"[[{raw_slug_mapping[target]}{label_part}]]"

        return f"[[{inner}]]"
