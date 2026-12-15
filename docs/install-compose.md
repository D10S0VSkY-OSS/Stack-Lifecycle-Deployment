# Docker Compose

One machine with Docker and Compose 2.24 or later. Allow 4 GB of memory for light and 8 GB for Pro.

## Install

```sh
git clone https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment.git
cd Stack-Lifecycle-Deployment/deploy/compose
./init.sh light        # or: ./init.sh pro
docker compose up -d
docker compose exec api python first_admin.py
```

Open <http://localhost:3110> and continue with [first steps](first-steps.md).

`init.sh` writes `.env` with a new random value for every secret. It never overwrites an existing one.

> Back up `.env`. Without its `SLD_SECRET_VAULT`, the cloud credentials in the database cannot be read again.

To build the images from the source instead of downloading them, run `docker compose up -d --build`.

## Put it on a domain

The portal listens on `127.0.0.1:3110`, and no other service is published. Put a reverse proxy with TLS in front of it and tell the platform its address:

```sh
# .env
SLD_PUBLIC_URL=https://cloudstack.example.com
```

With Caddy, the whole configuration is:

```text
cloudstack.example.com {
    reverse_proxy 127.0.0.1:3110
}
```

Run `docker compose up -d` again. With an `https` address the session cookie is only sent over TLS.

## Settings

| Variable | Default | What it is |
| --- | --- | --- |
| `SLD_PUBLIC_URL` | `http://localhost:3110` | The address people open |
| `SLD_WEB_BIND` | `127.0.0.1:3110` | Where the portal listens |
| `SLD_VERSION` | `4.0.0` | Version of the images |
| `SLD_REGISTRY` | `d10s0vsky` | Your own registry, if you mirror the images |

For anything else, such as single sign-on or private clusters, add a `compose.override.yaml` and name it last in `COMPOSE_FILE`. See [configuration](configuration.md).

## Back up and upgrade

```sh
docker compose exec postgres pg_dump -U cloudstack cloudstack > cloudstack.sql
docker compose cp remote-state:/data ./states
```

To upgrade, back up, change `SLD_VERSION` and run `docker compose up -d`. The API migrates the database when it starts.
