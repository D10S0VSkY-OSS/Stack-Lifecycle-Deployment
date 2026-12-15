# Docker Compose

Eine Maschine mit Docker und Compose 2.24 oder neuer. Rechne mit 4 GB Speicher für Light und 8 GB für Pro.

## Installation

```sh
git clone https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment.git
cd Stack-Lifecycle-Deployment/deploy/compose
./init.sh light        # oder: ./init.sh pro
docker compose up -d
docker compose exec api python first_admin.py
```

Öffne <http://localhost:3110> und mach mit den [ersten Schritten](first-steps.md) weiter.

`init.sh` schreibt `.env` mit einem neuen Zufallswert für jedes Secret. Ein vorhandenes überschreibt es nie.

> Sichere `.env`. Ohne ihr `SLD_SECRET_VAULT` lassen sich die Cloud-Zugangsdaten in der Datenbank nicht mehr lesen.

Um die Images aus dem Quellcode zu bauen, statt sie herunterzuladen, führe `docker compose up -d --build` aus.

## Auf eine Domain legen

Das Portal lauscht auf `127.0.0.1:3110`, und kein anderer Service ist veröffentlicht. Setze einen Reverse Proxy mit TLS davor und teile der Plattform ihre Adresse mit:

```sh
# .env
SLD_PUBLIC_URL=https://cloudstack.example.com
```

Mit Caddy sieht die gesamte Konfiguration so aus:

```text
cloudstack.example.com {
    reverse_proxy 127.0.0.1:3110
}
```

Führe `docker compose up -d` erneut aus. Bei einer `https`-Adresse wird das Session-Cookie nur über TLS gesendet.

## Einstellungen

| Variable | Standard | Was sie ist |
| --- | --- | --- |
| `SLD_PUBLIC_URL` | `http://localhost:3110` | Die Adresse, die Leute öffnen |
| `SLD_WEB_BIND` | `127.0.0.1:3110` | Wo das Portal lauscht |
| `SLD_VERSION` | `4.0.0` | Version der Images |
| `SLD_REGISTRY` | `d10s0vsky` | Deine eigene Registry, falls du die Images spiegelst |

Für alles Weitere, etwa Single Sign-on oder private Cluster, lege eine `compose.override.yaml` an und nenne sie als Letzte in `COMPOSE_FILE`. Siehe [Konfiguration](configuration.md).

## Sichern und upgraden

```sh
docker compose exec postgres pg_dump -U cloudstack cloudstack > cloudstack.sql
docker compose cp remote-state:/data ./states
```

Zum Upgrade sicherst du, änderst `SLD_VERSION` und führst `docker compose up -d` aus. Die API migriert die Datenbank beim Start.
