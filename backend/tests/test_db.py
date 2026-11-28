from pathlib import Path

from gs.db import MIGRATIONS, connect, migrate


def test_migrate_fresh_and_idempotent(tmp_path: Path) -> None:
    conn = connect(tmp_path / "db.sqlite")
    assert migrate(conn) == len(MIGRATIONS)
    assert migrate(conn) == len(MIGRATIONS)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    expected = {"track", "content", "timeline", "playlist", "playlist_track", "job", "setting"}
    assert expected <= tables


def test_foreign_keys_cascade(tmp_path: Path) -> None:
    conn = connect(tmp_path / "db.sqlite")
    migrate(conn)
    conn.execute("INSERT INTO track (id, path, file_hash, size, mtime) VALUES (1, 'a', 'h', 1, 0)")
    conn.execute("INSERT INTO playlist (id, name) VALUES (1, 'p')")
    conn.execute("INSERT INTO playlist_track VALUES (1, 1, 0)")
    conn.execute("DELETE FROM track WHERE id = 1")
    assert conn.execute("SELECT count(*) FROM playlist_track").fetchone()[0] == 0
