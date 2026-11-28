from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gs import auth
from gs.api import create_app
from gs.config import Settings
from gs.db import connect

PASSWORD = "correct horse"  # noqa: S105


@pytest.fixture
def host(tmp_path: Path) -> Path:
    host = tmp_path / "host"
    (host / "Músicas" / "Rock").mkdir(parents=True)
    (host / ".ssh").mkdir()
    (host / "notes.txt").write_text("x")
    (tmp_path / "outside").mkdir()
    (host / "escape").symlink_to(tmp_path / "outside")
    return host


@pytest.fixture
def settings(tmp_path: Path, host: Path) -> Settings:
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<html>spa</html>")
    return Settings(data_dir=tmp_path / "data", web_dir=web, host_dir=host)


@pytest.fixture
def anon(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as c:
        yield c


@pytest.fixture
def client(anon: TestClient) -> TestClient:
    assert anon.post("/api/auth/setup", json={"password": PASSWORD}).status_code == 200
    return anon


def test_healthz_and_spa_are_public(anon: TestClient) -> None:
    assert anon.get("/healthz").json() == {"status": "ok"}
    assert "spa" in anon.get("/").text


def test_first_visit_sets_password_once(anon: TestClient) -> None:
    assert anon.get("/api/auth").json() == {"configured": False, "authenticated": False}
    assert anon.get("/api/fs").status_code == 401
    assert anon.post("/api/auth/setup", json={"password": "short"}).status_code == 422
    assert anon.post("/api/auth/setup", json={"password": PASSWORD}).status_code == 200
    assert anon.get("/api/auth").json() == {"configured": True, "authenticated": True}
    assert anon.post("/api/auth/setup", json={"password": "another one"}).status_code == 409


def test_login(client: TestClient) -> None:
    client.cookies.clear()
    assert client.get("/api/fs").status_code == 401
    assert client.post("/api/auth/login", json={"password": "wrong password"}).status_code == 401
    assert client.post("/api/auth/login", json={"password": PASSWORD}).status_code == 200
    assert client.get("/api/fs").status_code == 200


def test_reset_invalidates_session(client: TestClient, settings: Settings) -> None:
    auth.reset(connect(settings.db_path))
    assert client.get("/api/fs").status_code == 401
    assert client.get("/api/auth").json()["configured"] is False


def test_fs_lists_visible_dirs_only(client: TestClient) -> None:
    assert client.get("/api/fs").json() == {"path": "", "dirs": ["Músicas"]}
    assert client.get("/api/fs", params={"path": "Músicas"}).json()["dirs"] == ["Rock"]


@pytest.mark.parametrize("path", ["..", "../outside", "escape", "notes.txt", "missing"])
def test_fs_rejects_paths_outside_or_invalid(client: TestClient, path: str) -> None:
    assert client.get("/api/fs", params={"path": path}).status_code == 404


def test_music_folders_roundtrip_and_suggestion(client: TestClient) -> None:
    assert client.get("/api/settings/music-folders").json() == {
        "folders": [],
        "suggested": ["Músicas"],
    }
    put = client.put("/api/settings/music-folders", json={"folders": ["Músicas/Rock", "/Músicas"]})
    assert put.json() == {"folders": ["Músicas", "Músicas/Rock"], "suggested": []}
    assert client.get("/api/settings/music-folders").json() == put.json()
    bad = client.put("/api/settings/music-folders", json={"folders": ["../outside"]})
    assert bad.status_code == 404


def test_suggestion_reads_xdg_music_dir(client: TestClient, host: Path) -> None:
    (host / "Minhas Faixas").mkdir()
    (host / ".config").mkdir()
    (host / ".config" / "user-dirs.dirs").write_text('XDG_MUSIC_DIR="$HOME/Minhas Faixas"\n')
    suggested = client.get("/api/settings/music-folders").json()["suggested"]
    assert suggested == ["Minhas Faixas", "Músicas"]


def test_password_hash_roundtrip() -> None:
    stored = auth.hash_password(PASSWORD)
    assert auth.verify_password(PASSWORD, stored)
    assert not auth.verify_password("nope", stored)
