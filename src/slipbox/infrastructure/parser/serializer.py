"""AST serializer generating standard Zettelkasten Markdown documents."""

from __future__ import annotations

from slipbox.domain.models import NoteBody, NoteMetadata


class AstSerializer:
    """Serializes domain note aggregates into normalized Markdown documents."""

    def serialize(self, metadata: NoteMetadata, body: NoteBody) -> str:
        """Serializes metadata and structured body into standard Zettelkasten markdown."""
        parts: list[str] = []

        # 1. Frontmatter
        parts.append(self._serialize_frontmatter(metadata=metadata))
        parts.append("")

        # 2. Heading 1
        h1_line = f"# {body.h1_title}: {body.h1_subtitle}" if body.h1_subtitle else f"# {body.h1_title}"
        parts.append(h1_line)
        parts.append("")

        # 3. Prose Body
        if body.prose:
            parts.append(body.prose)
            parts.append("")

        # 4. Link Block
        if body.link_entries:
            parts.append("%% link-block %%")
            for entry in body.link_entries:
                target_str = entry.target.raw
                parts.append(f"- {target_str}: {entry.description}")
            parts.append("%%")
            parts.append("")

        # 5. Glossary Block
        if body.glossary_entries:
            parts.append("%% glossary-block %%")
            for g_entry in body.glossary_entries:
                term_str = g_entry.term.raw
                parts.append(f"- {term_str}: {g_entry.definition}")
            parts.append("%%")
            parts.append("")

        return "\n".join(parts).rstrip() + "\n"

    def _serialize_frontmatter(self, metadata: NoteMetadata) -> str:
        """Formats the YAML frontmatter section."""
        lines: list[str] = ["---"]
        lines.append(f'id: "{metadata.id.value}"')
        lines.append(f'title: "{metadata.title}"')

        if metadata.abstract is not None:
            # Escape quotes if present
            cleaned_abstract = metadata.abstract.value.replace('"', '\\"')
            lines.append(f'abstract: "{cleaned_abstract}"')

        lines.append(f'date: "{metadata.date.value}"')
        lines.append(f'language: "{metadata.language.value}"')

        if metadata.tags:
            lines.append("tags:")
            for tag in metadata.tags:
                lines.append(f'  - "{tag.value}"')
        else:
            lines.append("tags: []")

        if metadata.alias:
            lines.append("alias:")
            for alias in metadata.alias:
                lines.append(f'  - "{alias}"')
        else:
            lines.append("alias: []")

        lines.append("---")

        return "\n".join(lines)
