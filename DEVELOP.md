# Development guide

This project is a set of independent Python services (`sld-api-backend`,
`sld-remote-state`, `sld-worker`) and the Next.js web (`web/`). Each one owns its
`pyproject.toml` + `uv.lock` as the single source of truth for dependencies,
managed with [uv](https://docs.astral.sh/uv/).

A root `Makefile` wraps the common workflows — run `make help` to list them.

## Prerequisites

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Docker + Docker Compose (for the backing services)

## Fast local loop (recommended)

Run the backing services in Docker and the service you are working on natively
with hot reload:

```bash
make install          # uv sync (+ dev deps) for every service
cp sld-api-backend/.env.example sld-api-backend/.env   # then edit secrets
make infra            # start postgres + redis + rabbit + mongo
make run-api          # API on :8000 with --reload
# in another terminal:
make run-worker       # Celery worker
```

Each `run-*` target loads that service's `.env` (copy it from `.env.example`
and point the hosts at `127.0.0.1`). Generate real secrets — the shipped
defaults are insecure:

```bash
python -c "import secrets; print(secrets.token_hex(32))"                       # SLD_SECRET_KEY / SECRET_KEY
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"  # SLD_SECRET_VAULT
```

> `SLD_SECRET_VAULT` is the Fernet key that encrypts stored cloud credentials: keep
> it stable, or the stored ones can no longer be read.

## Full stack in Docker

```bash
make up        # build + start every service
make logs      # tail
make down
```

### First-run seeding

On a fresh database, create the initial admin (username defaults to "admin"):

```bash
API=http://localhost:8000/api/v2
curl -s -X POST $API/setup -H 'Content-Type: application/json' \
  -d '{"password":"Password08@"}'
TOKEN=$(curl -s -X POST $API/auth/token -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"Password08@"}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
```

Schedules run inside the platform: `make run-schedule` starts Celery beat and the
dispatcher from the API's code (no bot user).

## Corporate TLS-inspection networks (e.g. Netskope/Zscaler)

If `terraform init` in the worker fails with
`x509: certificate signed by unknown authority`, your network has a
TLS-intercepting proxy whose root CA the container doesn't trust. Add a local,
gitignored override (it is auto-merged by the `make` targets when present):

```bash
# 1) build a combined bundle (public CAs + the corporate CA) while the stack is up
docker compose -f play-with-sld/docker/docker-compose.dev.yml exec -T worker sh -c '\
  cat /etc/ssl/certs/ca-certificates.crt; \
  echo | openssl s_client -showcerts -connect registry.terraform.io:443 \
    -servername registry.terraform.io 2>/dev/null \
    | awk "/BEGIN CERTIFICATE/{c++} c>1{print}"' \
  > play-with-sld/docker/certs/corporate-ca-bundle.crt

# 2) create play-with-sld/docker/docker-compose.override.yml that mounts the
#    bundle into the worker and sets SSL_CERT_FILE / REQUESTS_CA_BUNDLE /
#    CURL_CA_BUNDLE / GIT_SSL_CAINFO to /certs/ca-bundle.crt (see the worker
#    service example committed history / this section).

make up   # the override is merged automatically
```

terraform (Go), git and python all honour those env vars, so init/clone/registry
calls succeed without rebuilding the image. The override and `certs/` are
gitignored — they are environment-specific and must not be committed.

## Quality gate

```bash
make ci            # everything GitHub checks: secrets, quality, layers, security, tests
make lint          # ruff check (every service)
make format        # ruff format (every service)
make test          # unit tests (api-backend)
```

## Documentation site

`docs/` is the site that GitHub Pages builds. To see it as it will be published:

```bash
docker run --rm -v "$PWD:/github/workspace" -e GITHUB_WORKSPACE=/github/workspace \
  -e GITHUB_REPOSITORY=D10S0VSkY-OSS/Stack-Lifecycle-Deployment \
  -e INPUT_SOURCE=docs -e INPUT_DESTINATION=_site \
  ghcr.io/actions/jekyll-build-pages:v1.0.13
python3 -m http.server -d _site 4000   # http://localhost:4000/
```

## Dependencies

- Add/upgrade a dependency: edit `<service>/pyproject.toml`, then `cd <service> && uv lock`.
- Refresh all lockfiles: `make lock`.
- Docker images install from `pyproject.toml` + `uv.lock` via `uv sync --frozen`
  (no `requirements.txt`).
