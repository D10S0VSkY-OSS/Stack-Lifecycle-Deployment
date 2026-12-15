# API

The portal, the terminal client and MCP use the same REST API, so anything you do by hand can be a script.

The reference is in your own install, at `/api/v2/docs`, and the OpenAPI document at `/api/v2/openapi.json`. The installers do not publish the API. To reach it from your machine:

```sh
kubectl -n cloudstack port-forward svc/cloudstack-api 8000
```

With Docker Compose, add the port in a `compose.override.yaml`:

```yaml
services:
  api:
    ports: ["127.0.0.1:8000:8000"]
```

## Sign in

```sh
curl -s http://localhost:8000/api/v2/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"username": "admin", "password": "..."}'
```

Send the `access_token` as `Authorization: Bearer ...`. For scripts, create an API key in the portal: it has its own role and can be revoked.

## Rules that hold everywhere

- Lists that can grow are paged: they answer `items` and `next_cursor`. Send it back as `cursor`.
- Creating a deployment takes an `Idempotency-Key` header, so a retry never deploys twice.
- Errors have one shape, with a stable code and the id to look for in the log:

```json
{"error": {"code": "SCAN_WORKER_DISABLED", "message": "...", "status": 503, "request_id": "..."}}
```

- Something you may not see answers `404`, not `403`.

## Terminal client

[`sld-cli`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/sld-cli) lists resources, exports them to CSV and asks the assistant.

## MCP

The `mcp` service listens on port 9009, path `/mcp` (streamable HTTP). It is read-only.

1. Create a token with `POST /api/v2/workspaces/{ws}/mcp-tokens` and the body `{"name": "my-ide"}`. It is shown once.
2. Send it as `Authorization: Bearer sldmt_...` from your client.
3. Revoke it with `DELETE /api/v2/workspaces/{ws}/mcp-tokens/{id}`.

A token reads what you read, in one workspace, and expires after 90 days.
