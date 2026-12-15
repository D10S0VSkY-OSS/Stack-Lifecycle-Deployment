# Asistente

Kiboop responde preguntas sobre tu infraestructura y actúa cuando tú confirmas. Funciona con un modelo que pones tú.

## Conecta tu modelo

Abre **Mi cuenta → Tu modelo para Kiboop** y elige una opción:

| Conexión | Qué pegas |
| --- | --- |
| Suscripción de Claude | El token que imprime `claude setup-token` |
| Suscripción de ChatGPT (Codex) | El contenido de `~/.codex/auth.json`, tras `codex login` |
| API de Anthropic | La clave |
| API de OpenAI | La clave |
| Pasarela compatible con Anthropic | Su dirección y su clave |

La conexión es tuya: responde a tus preguntas y a las de nadie más. Se cifra antes de guardarse y no se vuelve a mostrar.

> Una suscripción es personal. Úsala solo para ti y comprueba que los términos de tu proveedor permiten este uso.

Para Codex, inicia sesión expresamente para Kiboop. La sesión se renueva dentro de la plataforma, así que la copia de tu ordenador deja de funcionar pasado un tiempo.

Una clave incorrecta no se detecta al guardarla, sino en la primera pregunta.

## Qué puede hacer

- **Leer** lo que lee tu rol: deployments, stacks, logs, costes y hallazgos.
- **Actuar** cuando confirmas: prepara un plan, un deployment o una programación, y tú pulsas el botón.
- **Explicar** por qué falló una ejecución, a partir de su log.

## Una pasarela en una dirección privada

La plataforma solo se conecta a direcciones `https` públicas. Para usar una pasarela en tu propia red, inclúyela en la API:

```sh
SLD_ASSISTANT_GATEWAY_ALLOWLIST=litellm:4000
```

## Usa tu propio agente

Cualquier cliente MCP puede leer la plataforma con un token personal. Consulta [API y MCP](api.md#mcp).
