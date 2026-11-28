from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gs.api import create_app
from gs.config import Settings

TOKEN = "secret-token"  # noqa: S105


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<html>spa</html>")
    host = tmp_path / "host"
    (host / "Music" / "Rock").mkdir(parents=True)
    (host / ".ssh").mkdir()
    (host / "notes.txt").write_text("x")
    (tmp_path / "outside").mkdir()
    (host / "escape").symlink_to(tmp_path / "outside")
    settings = Settings(token=TOKEN, data_dir=tmp_path / "data", web_dir=web, host_dir=host)
    with TestClient(create_app(settings), headers={"Authorization": f"Bearer {TOKEN}"}) as c:
        yield c


def test_healthz_is_public(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/healthz").json() == {"status": "ok"}


def test_api_requires_token(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.get("/api/session").status_code == 401
    assert client.get("/api/session", headers={"Authorization": "Bearer nope"}).status_code == 401
    ok = client.get("/api/session", headers={"Authorization": f"Bearer {TOKEN}"})
    assert ok.status_code == 200


def test_login_sets_cookie(client: TestClient) -> None:
    client.headers.pop("Authorization")
    assert client.post("/api/login", json={"token": "nope"}).status_code == 401
    assert client.post("/api/login", json={"token": TOKEN}).status_code == 200
    assert client.get("/api/session").status_code == 200


def test_spa_served(client: TestClient) -> None:
    assert "spa" in client.get("/").text


def test_fs_lists_visible_dirs_only(client: TestClient) -> None:
    assert client.get("/api/fs").json() == {"path": "", "dirs": ["Music"]}
    assert client.get("/api/fs", params={"path": "Music"}).json()["dirs"] == ["Rock"]


@pytest.mark.parametrize("path", ["..", "../outside", "escape", "notes.txt", "missing"])
def test_fs_rejects_paths_outside_or_invalid(client: TestClient, path: str) -> None:
    assert client.get("/api/fs", params={"path": path}).status_code == 404


def test_music_folders_roundtrip(client: TestClient) -> None:
    assert client.get("/api/settings/music-folders").json() == {"folders": []}
    put = client.put("/api/settings/music-folders", json={"folders": ["Music/Rock", "/Music"]})
    assert put.json() == {"folders": ["Music", "Music/Rock"]}
    assert client.get("/api/settings/music-folders").json() == put.json()
    bad = client.put("/api/settings/music-folders", json={"folders": ["../outside"]})
    assert bad.status_code == 404
