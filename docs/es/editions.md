# Ediciones

Las dos ediciones son el mismo código open source y las mismas imágenes. Light ejecuta menos servicios; Pro añade escaneos de seguridad, políticas y una cola duradera.

| | Light | Pro |
| --- | --- | --- |
| Deployments, workflows, programaciones, drift | Sí | Sí |
| Workspaces, roles, single sign-on | Sí | Sí |
| Presupuestos y estimaciones de coste | Sí | Sí |
| Asistente, API y MCP | Sí | Sí |
| Clústeres de Kubernetes | Sí | Sí |
| Escaneos de postura de cuentas cloud | No | Sí |
| Escaneos de IaC | No | Sí |
| Políticas de gobernanza programadas | No | Sí |
| Políticas OPA que pueden detener un deployment | No | Sí |
| Cola | Redis | RabbitMQ (Redis en las nubes gestionadas) |
| Servicios | 8 | 11 |
| Memoria en reposo | Alrededor de 1 GB | Alrededor de 1,2 GB |

Un plan o un apply necesita más memoria mientras se ejecuta: reserva 4 GB para Light y 8 GB para Pro.

## Qué se ejecuta

| Servicio | Imagen | Light | Pro | Qué hace |
| --- | --- | --- | --- | --- |
| web | `sld-web` | Sí | Sí | El portal. El único servicio al que llega la gente. |
| api | `sld-api` | Sí | Sí | Reglas, permisos y datos. Migra la base de datos al arrancar. |
| schedule | `sld-api` | Sí | Sí | Lanza lo que toca. |
| worker | `sld-worker` | Sí | Sí | Ejecuta Terraform y los demás motores. |
| remote-state | `sld-remote-state` | Sí | Sí | States de Terraform, con locks e historial. |
| mcp | `sld-mcp` | Sí | Sí | Herramientas de solo lectura para el asistente y tus propios agentes. |
| postgres | `postgres` | Sí | Sí | La base de datos. |
| redis | `redis` | Sí | Sí | Locks, logs en vivo y, en Light, la cola. |
| scanner | `sld-scanner` | No | Sí | Escaneos y políticas de gobernanza. |
| opa | `openpolicyagent/opa` | No | Sí | Evalúa tus políticas. |
| rabbitmq | `rabbitmq` | No | Sí | La cola, guardada en disco. |

## Pedir un escaneo a Light

La API responde `503` con el código `SCAN_WORKER_DISABLED`. Nada espera en una cola que nadie lee.

## Cambiar de edición

Los datos se quedan donde están en ambos sentidos. Deja que terminen antes los jobs en ejecución, porque las dos ediciones usan colas distintas.

- **Docker Compose**: define `COMPOSE_FILE=compose.yaml:compose.pro.yaml` en `.env` y ejecuta `docker compose up -d`. Para volver, defínelo como `compose.yaml` y añade `--remove-orphans`.
- **Kubernetes**: `helm upgrade` con o sin `-f values-pro.yaml`.
- **Google Cloud, AWS, Azure**: cambia `edition` y haz apply.
