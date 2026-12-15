# API

Le portail, le client terminal et MCP utilisent la même API REST : tout ce que vous faites à la main peut donc devenir un script.

La référence se trouve dans votre propre installation, à `/api/v2/docs`, et le document OpenAPI à `/api/v2/openapi.json`. Les installeurs ne publient pas l'API. Pour y accéder depuis votre machine :

```sh
kubectl -n cloudstack port-forward svc/cloudstack-api 8000
```

Avec Docker Compose, ajoutez le port dans un `compose.override.yaml` :

```yaml
services:
  api:
    ports: ["127.0.0.1:8000:8000"]
```

## Se connecter

```sh
curl -s http://localhost:8000/api/v2/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"username": "admin", "password": "..."}'
```

Envoyez l'`access_token` dans `Authorization: Bearer ...`. Pour les scripts, créez une clé d'API dans le portail : elle a son propre rôle et peut être révoquée.

## Règles valables partout

- Les listes qui peuvent grandir sont paginées : elles répondent `items` et `next_cursor`. Renvoyez ce dernier dans `cursor`.
- La création d'un déploiement prend un en-tête `Idempotency-Key`, pour qu'un nouvel essai ne déploie jamais deux fois.
- Les erreurs ont une seule forme, avec un code stable et l'identifiant à chercher dans le log :

```json
{"error": {"code": "SCAN_WORKER_DISABLED", "message": "...", "status": 503, "request_id": "..."}}
```

- Une ressource que vous n'avez pas le droit de voir répond `404`, pas `403`.

## Client terminal

[`sld-cli`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/sld-cli) liste les ressources, les exporte en CSV et interroge l'assistant.

## MCP

Le service `mcp` écoute sur le port 9009, chemin `/mcp` (streamable HTTP). Il est en lecture seule.

1. Créez un token avec `POST /api/v2/workspaces/{ws}/mcp-tokens` et le corps `{"name": "my-ide"}`. Il n'est affiché qu'une fois.
2. Envoyez-le dans `Authorization: Bearer sldmt_...` depuis votre client.
3. Révoquez-le avec `DELETE /api/v2/workspaces/{ws}/mcp-tokens/{id}`.

Un token lit ce que vous lisez, dans un seul workspace, et expire au bout de 90 jours.
