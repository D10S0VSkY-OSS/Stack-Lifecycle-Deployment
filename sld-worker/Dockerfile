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

# Reproducible install from the lockfile; project runs from the working dir.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

# ===== Stage 2: IaC CLIs (pinned, checksum verified) =====
FROM python:3.14-slim AS tools

ARG TERRAFORM_VERSION=1.17.3
ARG TOFU_VERSION=1.13.11
ARG TERRAGRUNT_VERSION=1.2.4
ARG PULUMI_VERSION=3.279.0
ARG AWSCLI_VERSION=2.43.3
ARG HELM_VERSION=4.3.0
ARG KUBECTL_VERSION=1.37.4
ARG INFRACOST_VERSION=0.10.54

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends curl unzip ca-certificates

COPY docker/install-iac-tools.sh /usr/local/bin/install-iac-tools
# The ARGs above reach the script as environment variables.
RUN mkdir -p /opt/iac/bin && install-iac-tools /opt/iac/bin /opt/iac/aws-cli

# Debian's Node is older than the LTS the AWS CDK CLI supports.
FROM node:24.23.0-trixie-slim AS node

# ===== Stage 3: Runtime =====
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

# Runtime dependencies: git is required to clone IaC repositories; openssh-client
# checks SSH (VPS) accounts and serves scripts that reach those servers.
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    git \
    openssh-client \
    ca-certificates \
    tzdata && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Image defaults of terraform, tofu, terragrunt, pulumi, helm, kubectl and the AWS CLI. Stacks
# pin their own version, which the worker downloads at run time.
COPY --from=tools /opt/iac /opt/iac
ENV PATH="/opt/iac/bin:$PATH"

# ansible-core for the ansible engine, in its own venv (never the worker's deps),
# every package hash-pinned.
COPY docker/ansible-requirements.txt /tmp/ansible-requirements.txt
RUN python -m venv /opt/ansible && \
    /opt/ansible/bin/pip install --no-cache-dir --disable-pip-version-check \
        --require-hashes -r /tmp/ansible-requirements.txt && \
    rm /tmp/ansible-requirements.txt

# Node.js runs the AWS CDK CLI and the Claude Code CLI; the latter powers the
# OPTIONAL import-reconcile agent (SLD_IMPORT_RECONCILE).
ARG AWS_CDK_VERSION=2.1149.0
ARG CLAUDE_CODE_VERSION=2.1.337
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && \
    ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx && \
    npm install -g "aws-cdk@${AWS_CDK_VERSION}" \
        "@anthropic-ai/claude-code@${CLAUDE_CODE_VERSION}" && \
    npm cache clean --force

# Create non-root user
RUN groupadd --gid 10000 sld && \
    useradd --uid 10000 --gid sld --shell /bin/bash --create-home sld

WORKDIR /app

# Copy the prebuilt virtualenv from the builder (kept root-owned, outside /app)
COPY --from=builder /opt/venv /opt/venv

# Copy application code
COPY . /app/
RUN chown -R sld:sld /app

USER sld
