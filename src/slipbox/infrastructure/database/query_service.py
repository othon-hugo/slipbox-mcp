"""High-performance faceted query service querying the SQLite Read Model."""

from __future__ import annotations

import re
from typing import Any

from slipbox.domain.enums import FolderScope, SupportedLanguage
from slipbox.infrastructure.database.connection import DatabaseConnectionManager


class SQLiteQueryService:
    """Read-only service executing faceted searches and graph queries on SQLite."""

    def __init__(self, connection_manager: DatabaseConnectionManager) -> None:
        self._conn_mgr = connection_manager

    def search_notes(
        self,
        query: str | None = None,
        is_regex: bool = False,
        folder: FolderScope = FolderScope.ALL,
        language: SupportedLanguage | None = None,
        tags: list[str] | None = None,
        tag_match_mode: str = "any",
        limit: int = 15,
        offset: int = 0,
        include_abstract: bool = False,
    ) -> list[dict[str, Any]]:
        """Faceted search across notes using SQL filtering."""
        where_clause, params = self._build_search_filters(
            folder=folder,
            language=language,
            query=query,
            is_regex=is_regex,
            tags=tags,
            tag_match_mode=tag_match_mode,
        )

        sql = f"""
            SELECT id, slug, title, abstract, folder, relative_path, date, language, updated_at
            FROM notes
            {where_clause}
            ORDER BY date DESC
            LIMIT ? OFFSET ?;
        """
        params.extend([limit, offset])

        with self._conn_mgr.get_connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
            results = [dict(row) for row in rows]

        if query and is_regex:
            results = self._filter_by_regex(results=results, query=query)

        if not include_abstract:
            return [
                {
                    "id": item["id"],
                    "slug": item["slug"],
                    "title": item["title"],
                    "folder": item["folder"],
                    "relative_path": item["relative_path"],
                }
                for item in results
            ]

        return results

    def _build_search_filters(
        self,
        folder: FolderScope,
        language: SupportedLanguage | None,
        query: str | None,
        is_regex: bool,
        tags: list[str] | None,
        tag_match_mode: str,
    ) -> tuple[str, list[Any]]:
        conditions: list[str] = []
        params: list[Any] = []

        if folder != FolderScope.ALL:
            conditions.append("folder = ?")
            params.append(folder.value)

        if language is not None:
            conditions.append("language = ?")
            params.append(language.value)

        if query and not is_regex:
            pattern = f"%{query}%"
            conditions.append("(title LIKE ? OR abstract LIKE ? OR prose LIKE ?)")
            params.extend([pattern, pattern, pattern])

        if tags:
            tag_sql, tag_params = self._build_tag_condition(tags=tags, mode=tag_match_mode)
            conditions.append(tag_sql)
            params.extend(tag_params)

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        return where_clause, params

    def _build_tag_condition(self, tags: list[str], mode: str) -> tuple[str, list[Any]]:
        placeholders = ", ".join("?" for _ in tags)

        if mode.lower() == "all":
            sql = f"""
                id IN (
                    SELECT note_id FROM note_tags
                    WHERE tag IN ({placeholders})
                    GROUP BY note_id
                    HAVING COUNT(DISTINCT tag) = ?
                )
            """
            return sql, [*tags, len(tags)]

        return f"id IN (SELECT note_id FROM note_tags WHERE tag IN ({placeholders}))", list(tags)

    def _filter_by_regex(self, results: list[dict[str, Any]], query: str) -> list[dict[str, Any]]:
        compiled = re.compile(query, re.IGNORECASE)
        filtered: list[dict[str, Any]] = []

        for item in results:
            target_str = f"{item['title']} {item.get('abstract', '')} {item['slug']}"
            if compiled.search(target_str):
                filtered.append(item)

        return filtered

    def get_incoming_connections(self, target_identifier: str) -> list[dict[str, Any]]:
        """Finds all notes that link to the target note."""
        clean_target = target_identifier.strip().removesuffix(".md")

        sql = """
            SELECT l.source_id, n.title AS source_title, n.folder AS source_folder,
                   n.relative_path AS source_path, l.description
            FROM note_links l
            JOIN notes n ON l.source_id = n.id
            WHERE l.target = ? OR l.target_id = ? OR l.target LIKE ?
            ORDER BY n.date DESC;
        """
        like_pattern = f"%{clean_target}%"

        with self._conn_mgr.get_connection() as conn:
            rows = conn.execute(sql, (clean_target, clean_target, like_pattern)).fetchall()

            return [dict(r) for r in rows]

    def get_outgoing_connections(self, source_id: str) -> list[dict[str, Any]]:
        """Lists all links emitted by a given source note."""
        sql = """
            SELECT target, alias, description, is_file, target_id
            FROM note_links
            WHERE source_id = ?
            ORDER BY id ASC;
        """
        with self._conn_mgr.get_connection() as conn:
            rows = conn.execute(sql, (source_id,)).fetchall()

            return [dict(r) for r in rows]

    def get_broken_file_references(self, folder: FolderScope = FolderScope.ALL) -> list[dict[str, Any]]:
        """Finds file links where target note does not exist in the database."""
        conditions = ["l.is_file = 1"]
        params: list[Any] = []

        if folder != FolderScope.ALL:
            conditions.append("n.folder = ?")
            params.append(folder.value)

        where_clause = f"WHERE {' AND '.join(conditions)}"
        sql = f"""
            SELECT l.source_id, n.title AS source_title, n.relative_path AS source_path,
                   l.target, l.description
            FROM note_links l
            JOIN notes n ON l.source_id = n.id
            {where_clause}
            AND NOT EXISTS (
                SELECT 1 FROM notes target_note
                WHERE target_note.slug = l.target
                   OR target_note.id = l.target_id
                   OR (target_note.id || '.' || target_note.slug) = l.target
            )
            ORDER BY n.relative_path ASC;
        """
        with self._conn_mgr.get_connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()

            return [dict(r) for r in rows]

    def inspect_vault_health(self) -> dict[str, Any]:
        """Calculates global metrics regarding notes, links, and health."""
        with self._conn_mgr.get_connection() as conn:
            total_notes = conn.execute("SELECT COUNT(*) FROM notes;").fetchone()[0]

            folder_rows = conn.execute("SELECT folder, COUNT(*) FROM notes GROUP BY folder;").fetchall()
            notes_by_folder = {r[0]: r[1] for r in folder_rows}

            total_links = conn.execute("SELECT COUNT(*) FROM note_links;").fetchone()[0]
            total_glossary = conn.execute("SELECT COUNT(*) FROM note_glossary;").fetchone()[0]

            lang_rows = conn.execute("SELECT language, COUNT(*) FROM notes GROUP BY language;").fetchall()
            languages = {r[0]: r[1] for r in lang_rows}

            # Orphan notes: 0 incoming and 0 outgoing links
            orphans_sql = """
                SELECT COUNT(*) FROM notes n
                WHERE NOT EXISTS (SELECT 1 FROM note_links WHERE source_id = n.id)
                  AND NOT EXISTS (
                      SELECT 1 FROM note_links
                      WHERE target = n.slug
                         OR target_id = n.id
                         OR target = (n.id || '.' || n.slug)
                  );
            """
            orphan_count = conn.execute(orphans_sql).fetchone()[0]

            return {
                "total_notes": total_notes,
                "notes_by_folder": notes_by_folder,
                "total_links": total_links,
                "total_glossary_terms": total_glossary,
                "orphan_notes": orphan_count,
                "languages": languages,
            }

    def inspect_vault_taxonomy(self) -> list[dict[str, Any]]:
        """Returns all tags sorted by frequency."""
        sql = """
            SELECT tag, COUNT(*) AS note_count
            FROM note_tags
            GROUP BY tag
            ORDER BY note_count DESC, tag ASC;
        """
        with self._conn_mgr.get_connection() as conn:
            rows = conn.execute(sql).fetchall()

            return [{"tag": r["tag"], "count": r["note_count"]} for r in rows]
