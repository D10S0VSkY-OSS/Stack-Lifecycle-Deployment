FROM ghcr.io/astral-sh/uv:python3.14-trixie-slim
WORKDIR /srv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
COPY main.py ./
USER nobody
EXPOSE 8080
CMD [".venv/bin/uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8080"]
