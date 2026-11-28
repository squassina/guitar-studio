import hmac
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from gs.config import Settings
from gs.db import connect, migrate

COOKIE = "gs_token"
COOKIE_MAX_AGE = 60 * 60 * 24 * 30


class Login(BaseModel):
    token: str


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

    app.include_router(protected)

    if cfg.web_dir.is_dir():
        app.mount("/", StaticFiles(directory=cfg.web_dir, html=True), name="web")

    return app
