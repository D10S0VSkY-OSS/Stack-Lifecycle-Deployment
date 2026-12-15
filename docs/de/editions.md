# Editionen

Beide Editionen sind derselbe Open-Source-Code und dieselben Images. Light betreibt weniger Services; Pro bringt Sicherheitsscans, Richtlinien und eine dauerhafte Queue dazu.

| | Light | Pro |
| --- | --- | --- |
| Deployments, Workflows, Schedules, Drift | Ja | Ja |
| Workspaces, Rollen, Single Sign-on | Ja | Ja |
| Budgets und Kostenschätzungen | Ja | Ja |
| Assistent, API und MCP | Ja | Ja |
| Kubernetes-Cluster | Ja | Ja |
| Posture-Scans von Cloud-Konten | Nein | Ja |
| IaC-Scans | Nein | Ja |
| Geplante Governance-Richtlinien | Nein | Ja |
| OPA-Richtlinien, die ein Deployment stoppen können | Nein | Ja |
| Queue | Redis | RabbitMQ (Redis in den verwalteten Clouds) |
| Services | 8 | 11 |
| Speicher im Ruhezustand | Etwa 1 GB | Etwa 1,2 GB |

Ein Plan oder Apply braucht während des Laufs mehr Speicher: Rechne mit 4 GB für Light und 8 GB für Pro.

## Was läuft

| Service | Image | Light | Pro | Was er tut |
| --- | --- | --- | --- | --- |
| web | `sld-web` | Ja | Ja | Das Portal. Der einzige Service, den Menschen erreichen. |
| api | `sld-api` | Ja | Ja | Regeln, Berechtigungen und Daten. Migriert die Datenbank beim Start. |
| schedule | `sld-api` | Ja | Ja | Startet, was fällig ist. |
| worker | `sld-worker` | Ja | Ja | Führt Terraform und die anderen Engines aus. |
| remote-state | `sld-remote-state` | Ja | Ja | Terraform-States, mit Locks und Verlauf. |
| mcp | `sld-mcp` | Ja | Ja | Schreibgeschützte Tools für den Assistenten und deine eigenen Agents. |
| postgres | `postgres` | Ja | Ja | Die Datenbank. |
| redis | `redis` | Ja | Ja | Locks, Live-Logs und in Light die Queue. |
| scanner | `sld-scanner` | Nein | Ja | Scans und Governance-Richtlinien. |
| opa | `openpolicyagent/opa` | Nein | Ja | Wertet deine Richtlinien aus. |
| rabbitmq | `rabbitmq` | Nein | Ja | Die Queue, auf Disk gespeichert. |

## Einen Scan in Light anfordern

Die API antwortet mit `503` und dem Code `SCAN_WORKER_DISABLED`. Nichts wartet in einer Queue, die niemand liest.

## Edition wechseln

Die Daten bleiben in beide Richtungen, wo sie sind. Lass zuerst die laufenden Jobs fertig werden, denn die beiden Editionen nutzen unterschiedliche Queues.

- **Docker Compose**: Setze `COMPOSE_FILE=compose.yaml:compose.pro.yaml` in `.env` und führe `docker compose up -d` aus. Um zurückzugehen, setze es auf `compose.yaml` und füge `--remove-orphans` hinzu.
- **Kubernetes**: `helm upgrade` mit oder ohne `-f values-pro.yaml`.
- **Google Cloud, AWS, Azure**: Ändere `edition` und wende an.
