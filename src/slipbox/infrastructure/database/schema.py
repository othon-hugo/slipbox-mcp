"""Relational schema DDL and migrations for the SQLite Read Model."""

from __future__ import annotations

import sqlite3

DDL_STATEMENTS = """
CREATE TABLE IF NOT EXISTS notes (
    id TEXT PRIMARY KEY,
    slug TEXT NOT NULL,
    title TEXT NOT NULL,
    abstract TEXT,
    folder TEXT NOT NULL,
    relative_path TEXT NOT NULL UNIQUE,
    date TEXT NOT NULL,
    language TEXT NOT NULL,
    prose TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS note_tags (
    note_id TEXT NOT NULL,
    tag TEXT NOT NULL,
    PRIMARY KEY (note_id, tag),
    FOREIGN KEY (note_id) REFERENCES notes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS note_aliases (
    note_id TEXT NOT NULL,
    alias TEXT NOT NULL,
    PRIMARY KEY (note_id, alias),
    FOREIGN KEY (note_id) REFERENCES notes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS note_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL,
    target TEXT NOT NULL,
    alias TEXT,
    description TEXT NOT NULL,
    is_file INTEGER NOT NULL,
    target_id TEXT,
    FOREIGN KEY (source_id) REFERENCES notes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS note_glossary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    note_id TEXT NOT NULL,
    term TEXT NOT NULL,
    alias TEXT,
    definition TEXT NOT NULL,
    is_file INTEGER NOT NULL,
    target_id TEXT,
    FOREIGN KEY (note_id) REFERENCES notes(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS canvas_maps (
    slug TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    relative_path TEXT NOT NULL UNIQUE,
    language TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS canvas_nodes (
    id TEXT NOT NULL,
    canvas_slug TEXT NOT NULL,
    type TEXT NOT NULL,
    file TEXT,
    text TEXT,
    PRIMARY KEY (id, canvas_slug),
    FOREIGN KEY (canvas_slug) REFERENCES canvas_maps(slug) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS canvas_edges (
    id TEXT NOT NULL,
    canvas_slug TEXT NOT NULL,
    from_node TEXT NOT NULL,
    to_node TEXT NOT NULL,
    label TEXT,
    PRIMARY KEY (id, canvas_slug),
    FOREIGN KEY (canvas_slug) REFERENCES canvas_maps(slug) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_notes_slug ON notes(slug);
CREATE INDEX IF NOT EXISTS idx_notes_folder ON notes(folder);
CREATE INDEX IF NOT EXISTS idx_notes_relative_path ON notes(relative_path);
CREATE INDEX IF NOT EXISTS idx_note_links_target ON note_links(target);
CREATE INDEX IF NOT EXISTS idx_note_tags_tag ON note_tags(tag);
"""


def initialize_schema(connection: sqlite3.Connection) -> None:
    """Executes the DDL statements against the database connection."""
    connection.executescript(DDL_STATEMENTS)
