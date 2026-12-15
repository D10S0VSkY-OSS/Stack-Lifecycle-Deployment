# API

O portal, o cliente de terminal e o MCP usam a mesma API REST, então tudo o que você faz à mão pode virar um script.

A referência fica na sua própria instalação, em `/api/v2/docs`, e o documento OpenAPI em `/api/v2/openapi.json`. Os instaladores não publicam a API. Para acessá-la da sua máquina:

```sh
kubectl -n cloudstack port-forward svc/cloudstack-api 8000
```

Com Docker Compose, adicione a porta em um `compose.override.yaml`:

```yaml
services:
  api:
    ports: ["127.0.0.1:8000:8000"]
```

## Entrar

```sh
curl -s http://localhost:8000/api/v2/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"username": "admin", "password": "..."}'
```

Envie o `access_token` como `Authorization: Bearer ...`. Para scripts, crie uma API key no portal: ela tem sua própria função e pode ser revogada.

## Regras que valem em todo lugar

- As listas que podem crescer são paginadas: respondem `items` e `next_cursor`. Envie este último de volta como `cursor`.
- Criar um deployment exige o header `Idempotency-Key`, para que uma nova tentativa nunca faça o deploy duas vezes.
- Os erros têm um único formato, com um código estável e o id para procurar no log:

```json
{"error": {"code": "SCAN_WORKER_DISABLED", "message": "...", "status": 503, "request_id": "..."}}
```

- O que você não pode ver responde `404`, não `403`.

## Cliente de terminal

O [`sld-cli`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/sld-cli) lista recursos, exporta para CSV e consulta o assistente.

## MCP

O serviço `mcp` escuta na porta 9009, no caminho `/mcp` (streamable HTTP). Ele é somente leitura.

1. Crie um token com `POST /api/v2/workspaces/{ws}/mcp-tokens` e o corpo `{"name": "my-ide"}`. Ele é mostrado uma única vez.
2. Envie-o como `Authorization: Bearer sldmt_...` a partir do seu cliente.
3. Revogue-o com `DELETE /api/v2/workspaces/{ws}/mcp-tokens/{id}`.

Um token lê o que você lê, em um único workspace, e expira após 90 dias.
