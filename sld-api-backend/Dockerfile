# syntax=docker/dockerfile:1.4
# ===== Stage 1: Builder =====
FROM python:3.14-slim AS builder

LABEL maintainer="D10S0VSkY"

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv

# Build dependencies
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    build-essential \
    libssl-dev \
    libffi-dev \
    pkg-config \
    curl \
    ca-certificates

# Install uv
RUN curl -LsSf https://astral.sh/uv/install.sh | sh && \
    cp /root/.local/bin/uv /usr/local/bin/uv && \
    chmod +x /usr/local/bin/uv

WORKDIR /app

# Install dependencies from the lockfile (reproducible). pyproject.toml is the
# single source of truth; the project itself is not installed (code runs from
# the working dir), matching how the services are launched.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

# Optional eventing sinks (deployment lifecycle events): Kafka + GCP Pub/Sub.
# Installed outside the lockfile (no uv.lock churn) into the project venv; the
# dispatcher lazy-imports them, so they're only used when configured in
# Settings → Eventing. google-auth also reads the GCP cost recommendations.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --python /opt/venv/bin/python "kafka-python>=2.0.2" "google-cloud-pubsub>=2.21.0" "google-auth[requests]>=2.40"

# Node for the assistant's CLIs (same pin as sld-worker).
FROM node:24.23.0-trixie-slim AS node

# ===== Stage 2: Runtime =====
FROM python:3.14-slim

LABEL maintainer="D10S0VSkY"

ENV LC_ALL=C.UTF-8 \
    LANG=C.UTF-8 \
    TZ=Europe/Madrid \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

# Set timezone
RUN echo $TZ > /etc/timezone && \
    ln -snf /usr/share/zoneinfo/$TZ /etc/localtime

# Runtime dependencies only
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    git \
    tzdata && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# The assistant's CLIs, Claude Code (same version as sld-worker) and Codex. Each turn runs
# one as a child process of the API, on the model connection of the person who asks.
# A new Codex version needs its config switches checked again (codex_cli.py, LOCKDOWN).
ARG CLAUDE_CODE_VERSION=2.1.337
ARG CODEX_VERSION=0.177.4
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && \
    npm install -g "@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}" "@openai/codex@${CODEX_VERSION}" && \
    npm cache clean --force && \
    claude --version && \
    codex --version

# Create non-root user
RUN groupadd --gid 10000 sld && \
    useradd --uid 10000 --gid sld --shell /bin/bash --create-home sld

WORKDIR /app

# Copy the prebuilt virtualenv from the builder (kept root-owned, outside /app)
COPY --from=builder /opt/venv /opt/venv
# Pinned OPA CLI: vets policies and tries drafts in a subprocess (src/opa_policies).
COPY --from=openpolicyagent/opa:1.10.1-static@sha256:e1f196b5316301785d5251543c9d0f3f6c83ce6ac23263b494730427fa80e248 /opa /usr/local/bin/opa

# Copy application code
COPY . /app/
RUN chown -R sld:sld /app

USER sld
