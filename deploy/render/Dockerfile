# syntax=docker/dockerfile:1.7
#
# Sentinel in one container: the API, which also serves the website. For hosts that run a
# single small container, such as Render's free plan (docs/deployment.md). Everywhere else
# use backend/Dockerfile and frontend/Dockerfile. Build from the repository root:
#
#     docker build -f deploy/render/Dockerfile -t sentinel-render .
#
# The database is elsewhere: set DATABASE_URL. Keep the versions in step with
# backend/Dockerfile; tests/backend/test_render_deployment.py checks them.

ARG PYTHON_VERSION=3.13
ARG UV_VERSION=0.12.3

# --- Gitleaks: pinned release, checksum verified -------------------------------------
FROM debian:bookworm-slim AS gitleaks

ARG GITLEAKS_VERSION=8.30.1
ARG GITLEAKS_SHA256_AMD64=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
ARG GITLEAKS_SHA256_ARM64=e4a487ee7ccd7d3a7f7ec08657610aa3606637dab924210b3aee62570fb4b080
ARG TARGETARCH

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

RUN set -eu; \
    case "${TARGETARCH:-amd64}" in \
        amd64) asset=x64; sha256="${GITLEAKS_SHA256_AMD64}" ;; \
        arm64) asset=arm64; sha256="${GITLEAKS_SHA256_ARM64}" ;; \
        *) echo "unsupported architecture: ${TARGETARCH}" >&2; exit 1 ;; \
    esac; \
    curl -fsSLo /tmp/gitleaks.tar.gz \
        "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/gitleaks_${GITLEAKS_VERSION}_linux_${asset}.tar.gz"; \
    echo "${sha256}  /tmp/gitleaks.tar.gz" | sha256sum -c -; \
    tar -xzf /tmp/gitleaks.tar.gz -C /usr/local/bin gitleaks; \
    gitleaks version

# --- Website: built to call the API on its own origin, compressed once here ------------
FROM node:22-alpine AS website

WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend ./
ENV VITE_API_BASE_URL=/ \
    VITE_API_MOCKING=false
RUN npm run build \
    && rm -f dist/mockServiceWorker.js \
    && find dist -type f \( -name '*.js' -o -name '*.css' -o -name '*.svg' -o -name '*.html' \) \
        -size +1k -exec gzip -9 -k {} +

# --- Dependencies: installed from uv.lock into /app/.venv ----------------------------
FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

FROM python:${PYTHON_VERSION}-slim-bookworm AS builder

COPY --from=uv /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=0

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache

COPY alembic.ini ./
COPY backend ./backend
# Compiled now, because a small server would otherwise spend its start on it every time.
RUN /app/.venv/bin/python -m compileall -q backend

# --- Runtime ------------------------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim-bookworm AS runtime

# git: gitleaks' "git" mode shells out to it to read repository history.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && git config --system --add safe.directory '*' \
    && groupadd --system --gid 10001 sentinel \
    && useradd --system --uid 10001 --gid sentinel --home-dir /home/sentinel --create-home sentinel

COPY --from=gitleaks /usr/local/bin/gitleaks /usr/local/bin/gitleaks
COPY --from=builder /app /app
COPY --from=website /app/dist /app/website
COPY --chmod=0755 backend/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    WEB_DIR=/app/website \
    PORT=10000

WORKDIR /app
USER sentinel:sentinel
EXPOSE 10000

ENTRYPOINT ["docker-entrypoint.sh"]
# One worker: startup recovery of interrupted scans (#65) assumes a single process.
CMD ["sh", "-c", "exec uvicorn backend.app.main:app --host 0.0.0.0 --port \"$PORT\""]
