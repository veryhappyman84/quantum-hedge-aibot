# QUANTUM HEDGE AI - development / research container (RESEARCH_ONLY).
# Multi-stage build: dependencies are installed strictly from uv.lock.
# The image exposes no ports and contains no execution or broker components.

# AUD-008: base image pinned by the multi-arch index digest read from Docker Hub by
# CI (run 48428925250, 2026-12-09). Verified for linux/amd64: Python 3.12.16,
# x86_64, Debian GNU/Linux 12 (bookworm). Both FROM lines use the literal reference
# so that Dependabot (OI-022) can propose digest updates; they must stay identical.

# --------------------------------------------------------------------- build
FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3 AS build
ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv
# AUD-009: uv bootstrap pinned by version and SHA-256 (pip --require-hashes).
COPY docker/uv-requirements.txt /tmp/uv-requirements.txt
RUN pip install --require-hashes --no-deps -r /tmp/uv-requirements.txt
WORKDIR /build
# Dependency layer first for caching; --locked fails if uv.lock is out of date.
COPY pyproject.toml uv.lock README.md .python-version ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

# ------------------------------------------------------------------- runtime
FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3 AS runtime
LABEL org.opencontainers.image.title="quantum-hedge-aibot" \
      org.opencontainers.image.description="QUANTUM HEDGE AI research engine - RESEARCH_ONLY, no execution" \
      org.opencontainers.image.version="0.1.0"
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/opt/venv/bin:$PATH \
    QH_CONFIG_DIR=/app/config \
    QH_ENVIRONMENT=container
RUN groupadd --system --gid 10001 qh \
 && useradd --system --uid 10001 --gid qh --no-create-home --shell /usr/sbin/nologin qh
COPY --from=build /opt/venv /opt/venv
WORKDIR /app
COPY --chown=root:root config ./config
USER 10001:10001
ENTRYPOINT ["quantum-hedge"]
CMD ["validate-config"]
