# syntax=docker/dockerfile:1.4
# ===== Stage 1: Builder (uv, reproducible from uv.lock) =====
FROM python:3.12-slim AS builder

LABEL maintainer="D10S0VSkY"

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends \
    build-essential libssl-dev libffi-dev curl ca-certificates

RUN curl -LsSf https://astral.sh/uv/install.sh | sh && \
    cp /root/.local/bin/uv /usr/local/bin/uv && chmod +x /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

# ===== Stage 2: Runtime =====
FROM python:3.12-slim

LABEL maintainer="D10S0VSkY"

ENV LC_ALL=C.UTF-8 \
    LANG=C.UTF-8 \
    TZ=Europe/Madrid \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

RUN echo $TZ > /etc/timezone && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime

RUN groupadd --gid 10000 sld && \
    useradd --uid 10000 --gid sld --shell /bin/bash --create-home sld

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY server.py api_catalog.py tenant_scope.py ui.py ui_actions.py overview_actions.py overview_tools.py compose_tools.py /app/
RUN chown -R sld:sld /app

USER sld
EXPOSE 9009
CMD ["python", "server.py"]
