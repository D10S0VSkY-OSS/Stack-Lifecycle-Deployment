# API

Das Portal, der Terminal-Client und MCP nutzen dieselbe REST-API. Alles, was du von Hand tust, lässt sich also auch skripten.

Die Referenz liegt in deiner eigenen Installation unter `/api/v2/docs`, das OpenAPI-Dokument unter `/api/v2/openapi.json`. Die Installer veröffentlichen die API nicht. So erreichst du sie von deinem Rechner aus:

```sh
kubectl -n cloudstack port-forward svc/cloudstack-api 8000
```

Bei Docker Compose fügst du den Port in einer `compose.override.yaml` hinzu:

```yaml
services:
  api:
    ports: ["127.0.0.1:8000:8000"]
```

## Anmelden

```sh
curl -s http://localhost:8000/api/v2/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"username": "admin", "password": "..."}'
```

Sende den `access_token` als `Authorization: Bearer ...`. Für Skripte legst du im Portal einen API-Key an: Er hat eine eigene Rolle und lässt sich widerrufen.

## Regeln, die überall gelten

- Listen, die wachsen können, sind paginiert: Sie liefern `items` und `next_cursor`. Sende ihn als `cursor` zurück.
- Zum Anlegen eines Deployments gehört ein `Idempotency-Key`-Header, damit ein erneuter Versuch nie zweimal deployt.
- Fehler haben eine einheitliche Form, mit einem stabilen Code und der ID, nach der du im Log suchst:

```json
{"error": {"code": "SCAN_WORKER_DISABLED", "message": "...", "status": 503, "request_id": "..."}}
```

- Etwas, das du nicht sehen darfst, antwortet mit `404`, nicht mit `403`.

## Terminal-Client

[`sld-cli`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/sld-cli) listet Ressourcen auf, exportiert sie als CSV und fragt den Assistenten.

## MCP

Der Service `mcp` lauscht auf Port 9009, Pfad `/mcp` (Streamable HTTP). Er ist schreibgeschützt.

1. Erstelle einen Token mit `POST /api/v2/workspaces/{ws}/mcp-tokens` und dem Body `{"name": "my-ide"}`. Er wird nur einmal angezeigt.
2. Sende ihn als `Authorization: Bearer sldmt_...` von deinem Client aus.
3. Widerrufe ihn mit `DELETE /api/v2/workspaces/{ws}/mcp-tokens/{id}`.

Ein Token liest, was du liest, in einem Workspace, und läuft nach 90 Tagen ab.
