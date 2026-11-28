import sqlite3
from pathlib import Path

# Append-only: each entry is one migration; index + 1 == PRAGMA user_version after it runs.
MIGRATIONS = [
    """
    CREATE TABLE track (
        id INTEGER PRIMARY KEY,
        path TEXT NOT NULL UNIQUE,
        file_hash TEXT NOT NULL,
        size INTEGER NOT NULL,
        mtime REAL NOT NULL,
        duration_s REAL,
        format TEXT,
        title TEXT,
        artist TEXT,
        album TEXT,
        version_tag TEXT,
        mbid_recording TEXT,
        id_confidence REAL,
        id_status TEXT NOT NULL DEFAULT 'pending',
        favorite INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX track_file_hash ON track(file_hash);

    CREATE TABLE content (
        id INTEGER PRIMARY KEY,
        track_id INTEGER NOT NULL REFERENCES track(id) ON DELETE CASCADE,
        kind TEXT NOT NULL CHECK (kind IN ('lyrics', 'chords')),
        provider TEXT NOT NULL,
        external_id TEXT,
        url TEXT,
        license_note TEXT,
        body TEXT NOT NULL,
        is_synced INTEGER NOT NULL DEFAULT 0,
        language TEXT,
        match_score REAL,
        fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        selected INTEGER NOT NULL DEFAULT 0
    );
    CREATE INDEX content_track ON content(track_id, kind);

    CREATE TABLE timeline (
        id INTEGER PRIMARY KEY,
        track_id INTEGER NOT NULL REFERENCES track(id) ON DELETE CASCADE,
        content_id INTEGER REFERENCES content(id) ON DELETE SET NULL,
        kind TEXT NOT NULL CHECK (kind IN ('lyrics_line', 'chord', 'section', 'beat')),
        events TEXT NOT NULL,
        algorithm TEXT NOT NULL,
        algorithm_version TEXT NOT NULL,
        confidence REAL,
        needs_review INTEGER NOT NULL DEFAULT 0,
        active INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX timeline_track ON timeline(track_id, kind, active);

    CREATE TABLE playlist (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE playlist_track (
        playlist_id INTEGER NOT NULL REFERENCES playlist(id) ON DELETE CASCADE,
        track_id INTEGER NOT NULL REFERENCES track(id) ON DELETE CASCADE,
        position INTEGER NOT NULL,
        PRIMARY KEY (playlist_id, position)
    );

    CREATE TABLE job (
        id INTEGER PRIMARY KEY,
        track_id INTEGER NOT NULL REFERENCES track(id) ON DELETE CASCADE,
        step TEXT NOT NULL,
        priority INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'queued'
            CHECK (status IN ('queued', 'running', 'done', 'failed', 'skipped')),
        attempts INTEGER NOT NULL DEFAULT 0,
        max_attempts INTEGER NOT NULL DEFAULT 3,
        run_after TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        started_at TEXT,
        heartbeat_at TEXT,
        finished_at TEXT,
        error TEXT,
        log TEXT
    );
    CREATE INDEX job_claim ON job(status, priority DESC, run_after);

    CREATE TABLE setting (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    """,
]


def connect(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def migrate(conn: sqlite3.Connection) -> int:
    """Apply pending migrations, each atomically. Returns the resulting schema version."""
    version: int = conn.execute("PRAGMA user_version").fetchone()[0]
    for number, sql in enumerate(MIGRATIONS[version:], start=version + 1):
        try:
            conn.executescript(f"BEGIN;\n{sql}\nPRAGMA user_version = {number};\nCOMMIT;")
        except sqlite3.Error:
            conn.rollback()
            raise
        version = number
    return version
