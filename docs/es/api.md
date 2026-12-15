# API

El portal, el cliente de terminal y MCP usan la misma API REST, así que todo lo que haces a mano puede ser un script.

La referencia está en tu propia instalación, en `/api/v2/docs`, y el documento OpenAPI en `/api/v2/openapi.json`. Los instaladores no publican la API. Para llegar a ella desde tu máquina:

```sh
kubectl -n cloudstack port-forward svc/cloudstack-api 8000
```

Con Docker Compose, añade el puerto en un `compose.override.yaml`:

```yaml
services:
  api:
    ports: ["127.0.0.1:8000:8000"]
```

## Iniciar sesión

```sh
curl -s http://localhost:8000/api/v2/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"username": "admin", "password": "..."}'
```

Envía el `access_token` como `Authorization: Bearer ...`. Para scripts, crea una API key en el portal: tiene su propio rol y se puede revocar.

## Reglas que valen en todas partes

- Las listas que pueden crecer están paginadas: responden `items` y `next_cursor`. Devuélvelo como `cursor`.
- Crear un deployment admite una cabecera `Idempotency-Key`, para que un reintento nunca despliegue dos veces.
- Los errores tienen una sola forma, con un código estable y el id que debes buscar en el log:

```json
{"error": {"code": "SCAN_WORKER_DISABLED", "message": "...", "status": 503, "request_id": "..."}}
```

- Lo que no puedes ver responde `404`, no `403`.

## Cliente de terminal

[`sld-cli`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/sld-cli) lista recursos, los exporta a CSV y consulta al asistente.

## MCP

El servicio `mcp` escucha en el puerto 9009, ruta `/mcp` (HTTP streamable). Es de solo lectura.

1. Crea un token con `POST /api/v2/workspaces/{ws}/mcp-tokens` y el cuerpo `{"name": "my-ide"}`. Se muestra una sola vez.
2. Envíalo como `Authorization: Bearer sldmt_...` desde tu cliente.
3. Revócalo con `DELETE /api/v2/workspaces/{ws}/mcp-tokens/{id}`.

Un token lee lo que lees tú, en un solo workspace, y caduca a los 90 días.
