import hmac
import json
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from gs.config import Settings
from gs.db import connect, migrate

COOKIE = "gs_token"
COOKIE_MAX_AGE = 60 * 60 * 24 * 30


class Login(BaseModel):
    token: str


class MusicFolders(BaseModel):
    folders: list[str]  # relative to the host mount (GS_HOST_DIR)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        cfg.data_dir.mkdir(parents=True, exist_ok=True)
        conn = connect(cfg.db_path)
        try:
            migrate(conn)
        finally:
            conn.close()
        yield

    def token_ok(candidate: str | None) -> bool:
        return candidate is not None and hmac.compare_digest(candidate.encode(), cfg.token.encode())

    def require_token(request: Request) -> None:
        # Cookie covers <audio src>, which cannot send an Authorization header.
        auth = request.headers.get("authorization", "")
        bearer = auth.removeprefix("Bearer ") if auth.startswith("Bearer ") else None
        if not (token_ok(bearer) or token_ok(request.cookies.get(COOKIE))):
            raise HTTPException(status_code=401, detail="unauthorized")

    app = FastAPI(title="Guitar Studio", lifespan=lifespan)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        conn = connect(cfg.db_path)
        try:
            conn.execute("SELECT 1")
        finally:
            conn.close()
        return {"status": "ok"}

    @app.post("/api/login")
    def login(body: Login, response: Response) -> dict[str, bool]:
        if not token_ok(body.token):
            raise HTTPException(status_code=401, detail="unauthorized")
        response.set_cookie(
            COOKIE, body.token, max_age=COOKIE_MAX_AGE, httponly=True, samesite="strict"
        )
        return {"ok": True}

    protected = APIRouter(prefix="/api", dependencies=[Depends(require_token)])

    @protected.get("/session")
    def session() -> dict[str, bool]:
        return {"ok": True}

    def host_path(rel: str) -> Path:
        """Resolve a path relative to the host mount; 404 unless it is a directory inside it."""
        root = cfg.host_dir.resolve()
        path = (root / rel.lstrip("/")).resolve()  # resolve() follows symlinks before the check
        if not path.is_relative_to(root) or not path.is_dir():
            raise HTTPException(status_code=404, detail="folder not found")
        return path

    @protected.get("/fs")
    def list_dirs(path: str = "") -> dict[str, object]:
        target = host_path(path)
        try:
            dirs = sorted(
                e.name
                for e in os.scandir(target)
                if not e.name.startswith(".") and e.is_dir(follow_symlinks=False)
            )
        except PermissionError:
            raise HTTPException(status_code=403, detail="permission denied") from None
        rel = target.relative_to(cfg.host_dir.resolve()).as_posix()
        return {"path": "" if rel == "." else rel, "dirs": dirs}

    @protected.get("/settings/music-folders")
    def get_music_folders() -> MusicFolders:
        conn = connect(cfg.db_path)
        try:
            row = conn.execute("SELECT value FROM setting WHERE key = 'music_folders'").fetchone()
        finally:
            conn.close()
        return MusicFolders(folders=json.loads(row[0]) if row else [])

    @protected.put("/settings/music-folders")
    def put_music_folders(body: MusicFolders) -> MusicFolders:
        root = cfg.host_dir.resolve()
        folders = sorted({host_path(f).relative_to(root).as_posix() for f in body.folders})
        conn = connect(cfg.db_path)
        try:
            with conn:
                conn.execute(
                    "INSERT INTO setting (key, value) VALUES ('music_folders', ?)"
                    " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                    (json.dumps(folders),),
                )
        finally:
            conn.close()
        return MusicFolders(folders=folders)

    app.include_router(protected)

    if cfg.web_dir.is_dir():
        app.mount("/", StaticFiles(directory=cfg.web_dir, html=True), name="web")

    return app
