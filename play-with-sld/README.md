# Development environment

Everything here runs the platform from the source, with emulated clouds. To install it, use
[`deploy/`](../deploy) instead.

## Start

```sh
cd play-with-sld/docker
docker compose -f docker-compose.dev.yml -f docker-compose.opa.yml \
  -f docker-compose.web.yml up -d --build
```

- Portal: <http://localhost:3110>
- API docs: <http://localhost:8000/api/v2/docs>

Secrets and settings come from `play-with-sld/.env` (git-ignored); pass it with
`--env-file ../.env`.

The ports listen on 127.0.0.1 only. To open them to your network, set
`SLD_BIND_ADDRESS=0.0.0.0` and `SLD_SSO_WEB_URL` to the address people use: creating
the first administrator then asks for the code from `setup_code.py`.

## Compose files

| File | Adds |
| --- | --- |
| `docker-compose.dev.yml` | API, workers, remote state, MCP, Postgres, Redis, RabbitMQ, MongoDB |
| `docker-compose.web.yml` | The portal |
| `docker-compose.opa.yml` | OPA and its policy bundle |
| `docker-compose.localstack.yml` | AWS emulator, a sample Git server and an SSH target (`vps-sshd`) |
| `docker-compose.egress.yml` | Egress proxy for the IaC worker |
| `docker-compose.public.yml` | A single public host behind a TLS proxy: strong secrets, restarts, only the portal on loopback |
| `docker-compose.ports.local.yml` | Example of a local override: other host ports for the API |

## Sample data

- `seed-v2-workspace.py`: a workspace, project and environment, a LocalStack AWS
  account, sample stacks for every engine and one deployment each. Re-runnable.
- `seed-vps-ssh.py`: an SSH (VPS) account plus Terraform and Ansible stacks
  against `vps-sshd`. Run it after the workspace seed; its docstring has the steps.

## Other folders

- `migrations/`: SQL for upgrading older installs (MySQL to Postgres, columns
  added later).
