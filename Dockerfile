FROM node:26.4-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.13.15-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PATH=/app/backend/.venv/bin:$PATH \
    GS_DATA_DIR=/data GS_WEB_DIR=/app/web
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev
COPY backend/gs ./gs
COPY --from=web /web/dist /app/web
RUN useradd --uid 1000 --create-home gs && mkdir /data && chown gs:gs /data
USER gs
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8080/healthz')"]
CMD ["uvicorn", "gs.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080"]
