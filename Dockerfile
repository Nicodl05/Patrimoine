# Base images are pinned by multi-arch index digest (linux/amd64 + linux/arm64).

# Static assets are architecture independent: build them on the native platform.
FROM --platform=$BUILDPLATFORM node:26.15.1-trixie-slim@sha256:a74d637856659a6f5bb7e8e815a0c9c0be1901711ae0d0279c1e8a53e8d0c27e AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv

FROM python:3.12.16-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS backend
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY backend/ ./
RUN uv sync --locked --no-dev --no-editable

FROM python:3.12.16-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76 AS runtime
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FOYER_DATA_DIR=/data \
    FOYER_STATIC_DIR=/app/static
# No package installer at runtime, including the wheel bundled with ensurepip.
RUN python -m pip uninstall --yes --root-user-action=ignore pip setuptools \
    && rm -rf /usr/local/lib/python3.12/ensurepip
WORKDIR /app
COPY --from=backend /app/.venv /app/.venv
COPY --from=frontend /app/frontend/dist /app/static
# A new named volume inherits this ownership and mode from the image.
RUN install -d -m 0700 -o 10001 -g 10001 /data
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --start-interval=2s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]
# 0.0.0.0 is inside the container only; Compose publishes on 127.0.0.1.
# Access log is off: request lines must not reach the logs.
CMD ["uvicorn", "foyer.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-server-header", "--limit-concurrency", "50"]
