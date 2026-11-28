import hmac
import json
import os
import re
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from gs import auth
from gs.config import Settings
from gs.db import connect, migrate

COOKIE = "gs_session"
COOKIE_MAX_AGE = 60 * 60 * 24 * 30
COMMON_MUSIC_DIRS = ("Music", "Músicas", "Música", "Musique", "Musik")


class Password(BaseModel):
    password: Annotated[str, Field(min_length=auth.MIN_PASSWORD, max_length=1024)]


class MusicFolders(BaseModel):
    folders: list[str]  # relative to the host mount (GS_HOST_DIR)
    suggested: list[str] = []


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

    def db() -> Iterator[sqlite3.Connection]:
        conn = connect(cfg.db_path)
        try:
            yield conn
        finally:
            conn.close()

    Db = Annotated[sqlite3.Connection, Depends(db)]

    def authenticated(request: Request, conn: sqlite3.Connection) -> bool:
        secret = auth.get(conn, "session_secret")
        cookie = request.cookies.get(COOKIE)
        return bool(secret and cookie and hmac.compare_digest(cookie, auth.session_token(secret)))

    def require_auth(request: Request, conn: Db) -> None:
        if not authenticated(request, conn):
            raise HTTPException(status_code=401, detail="unauthorized")

    def set_session(response: Response, token: str) -> None:
        response.set_cookie(COOKIE, token, max_age=COOKIE_MAX_AGE, httponly=True, samesite="strict")

    app = FastAPI(title="Guitar Studio", lifespan=lifespan)

    @app.get("/healthz")
    def healthz(conn: Db) -> dict[str, str]:
        conn.execute("SELECT 1")
        return {"status": "ok"}

    @app.get("/api/auth")
    def auth_status(request: Request, conn: Db) -> dict[str, bool]:
        return {
            "configured": auth.get(conn, "password_hash") is not None,
            "authenticated": authenticated(request, conn),
        }

    @app.post("/api/auth/setup")
    def setup(body: Password, response: Response, conn: Db) -> dict[str, bool]:
        # First visitor sets the password (home-LAN model); reset via `python -m gs.cli`.
        try:
            token = auth.setup(conn, body.password)
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=409, detail="already configured") from None
        set_session(response, token)
        return {"ok": True}

    @app.post("/api/auth/login")
    def login(body: Password, response: Response, conn: Db) -> dict[str, bool]:
        stored = auth.get(conn, "password_hash")
        secret = auth.get(conn, "session_secret")
        if not (stored and secret and auth.verify_password(body.password, stored)):
            raise HTTPException(status_code=401, detail="unauthorized")
        set_session(response, auth.session_token(secret))
        return {"ok": True}

    protected = APIRouter(prefix="/api", dependencies=[Depends(require_auth)])

    def host_path(rel: str) -> Path:
        """Resolve a path relative to the host mount; 404 unless it is a directory inside it."""
        root = cfg.host_dir.resolve()
        path = (root / rel.lstrip("/")).resolve()  # resolve() follows symlinks before the check
        if not path.is_relative_to(root) or not path.is_dir():
            raise HTTPException(status_code=404, detail="folder not found")
        return path

    def suggested_folders() -> list[str]:
        names = list(COMMON_MUSIC_DIRS)
        # Desktop Linux records the localized music folder here, e.g. XDG_MUSIC_DIR="$HOME/Músicas".
        user_dirs = cfg.host_dir / ".config" / "user-dirs.dirs"
        try:
            if m := re.search(r'^XDG_MUSIC_DIR="\$HOME/(.+)"', user_dirs.read_text(), re.M):
                names.insert(0, m.group(1))
        except OSError:
            pass
        found = [n for n in names if (cfg.host_dir / n).is_dir()]
        return list(dict.fromkeys(found))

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
    def get_music_folders(conn: Db) -> MusicFolders:
        value = auth.get(conn, "music_folders")
        folders = json.loads(value) if value else []
        return MusicFolders(folders=folders, suggested=[] if folders else suggested_folders())

    @protected.put("/settings/music-folders")
    def put_music_folders(body: MusicFolders, conn: Db) -> MusicFolders:
        root = cfg.host_dir.resolve()
        folders = sorted({host_path(f).relative_to(root).as_posix() for f in body.folders})
        with conn:
            conn.execute(
                "INSERT INTO setting (key, value) VALUES ('music_folders', ?)"
                " ON CONFLICT (key) DO UPDATE SET value = excluded.value",
                (json.dumps(folders),),
            )
        return MusicFolders(folders=folders, suggested=[] if folders else suggested_folders())

    app.include_router(protected)

    if cfg.web_dir.is_dir():
        app.mount("/", StaticFiles(directory=cfg.web_dir, html=True), name="web")

    return app
