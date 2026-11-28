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
    app = create_app(Settings(token=TOKEN, data_dir=tmp_path / "data", web_dir=web))
    with TestClient(app) as c:
        yield c


def test_healthz_is_public(client: TestClient) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}


def test_api_requires_token(client: TestClient) -> None:
    assert client.get("/api/session").status_code == 401
    assert client.get("/api/session", headers={"Authorization": "Bearer nope"}).status_code == 401
    ok = client.get("/api/session", headers={"Authorization": f"Bearer {TOKEN}"})
    assert ok.status_code == 200


def test_login_sets_cookie(client: TestClient) -> None:
    assert client.post("/api/login", json={"token": "nope"}).status_code == 401
    assert client.post("/api/login", json={"token": TOKEN}).status_code == 200
    assert client.get("/api/session").status_code == 200


def test_spa_served(client: TestClient) -> None:
    assert "spa" in client.get("/").text
