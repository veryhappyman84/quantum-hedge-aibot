# QUANTUM HEDGE AI - development / research container (RESEARCH_ONLY).
# Multi-stage build: dependencies are installed strictly from uv.lock.
# The image exposes no ports and contains no execution or broker components.

ARG PYTHON_IMAGE=python:3.12-slim-bookworm
ARG UV_VERSION=0.11.32

# --------------------------------------------------------------------- build
FROM ${PYTHON_IMAGE} AS build
ARG UV_VERSION
ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv
RUN pip install "uv==${UV_VERSION}"
WORKDIR /build
# Dependency layer first for caching; --locked fails if uv.lock is out of date.
COPY pyproject.toml uv.lock README.md .python-version ./
RUN uv sync --locked --no-dev --no-install-project
COPY src ./src
RUN uv sync --locked --no-dev --no-editable

# ------------------------------------------------------------------- runtime
FROM ${PYTHON_IMAGE} AS runtime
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
