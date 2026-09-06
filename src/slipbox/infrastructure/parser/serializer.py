"""AST serializer generating standard Zettelkasten Markdown documents."""

from __future__ import annotations

from slipbox.domain.models import GlossaryEntry, LinkEntry, NoteBody, NoteMetadata


class AstSerializer:
    """Serializes domain note aggregates into normalized Markdown documents."""

    def serialize(self, metadata: NoteMetadata, body: NoteBody) -> str:
        """Serializes metadata and structured body into standard Zettelkasten markdown."""
        parts: list[str] = [
            self._serialize_frontmatter(metadata=metadata),
            "",
            self._serialize_h1(body=body),
            "",
        ]

        if body.prose:
            parts.extend([body.prose, ""])

        if body.link_entries:
            parts.extend([*self._serialize_link_block(entries=body.link_entries), ""])

        if body.glossary_entries:
            parts.extend([*self._serialize_glossary_block(entries=body.glossary_entries), ""])

        return "\n".join(parts).rstrip() + "\n"

    def _serialize_h1(self, body: NoteBody) -> str:
        if body.h1_subtitle:
            return f"# {body.h1_title}: {body.h1_subtitle}"
        return f"# {body.h1_title}"

    def _serialize_link_block(self, entries: list[LinkEntry]) -> list[str]:
        lines = ["%% link-block %%"]
        for entry in entries:
            lines.append(f"- {entry.target.raw}: {entry.description}")
        lines.append("%%")
        return lines

    def _serialize_glossary_block(self, entries: list[GlossaryEntry]) -> list[str]:
        lines = ["%% glossary-block %%"]
        for g_entry in entries:
            lines.append(f"- {g_entry.term.raw}: {g_entry.definition}")
        lines.append("%%")
        return lines

    def _serialize_frontmatter(self, metadata: NoteMetadata) -> str:
        """Formats the YAML frontmatter section."""
        abstract_lines = (
            [f'abstract: "{metadata.abstract.value.replace(chr(34), chr(92) + chr(34))}"']
            if metadata.abstract is not None
            else []
        )
        tag_values = [t.value for t in metadata.tags]

        lines: list[str] = [
            "---",
            f'id: "{metadata.id.value}"',
            f'title: "{metadata.title}"',
            *abstract_lines,
            f'date: "{metadata.date.value}"',
            f'language: "{metadata.language.value}"',
            *self._serialize_yaml_list("tags", tag_values),
            *self._serialize_yaml_list("alias", metadata.alias),
            "---",
        ]
        return "\n".join(lines)

    def _serialize_yaml_list(self, key: str, items: list[str]) -> list[str]:
        if not items:
            return [f"{key}: []"]
        lines = [f"{key}:"]
        for item in items:
            lines.append(f'  - "{item}"')
        return lines
