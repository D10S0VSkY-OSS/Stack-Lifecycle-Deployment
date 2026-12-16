# Eventos y webhooks

Stack Lifecycle Deployment puede avisar a otros sistemas cuando un deployment empieza, termina bien o falla. Cubre apply, destroy, plan y drift, y viene desactivado por defecto.

## Actívalo

En **Configuración → Eventing**, define `SLD_EVENTING_ENABLED` como `true` y rellena los destinos que quieras notificar:

| Destino | Ajustes |
| --- | --- |
| Webhook para todos los deployments | `SLD_WEBHOOK_DEFAULT_URL` |
| Apache Kafka | `SLD_KAFKA_BOOTSTRAP_SERVERS`, `SLD_KAFKA_TOPIC` y, si los pide, el protocolo de seguridad y el usuario SASL |
| Google Cloud Pub/Sub | `SLD_PUBSUB_PROJECT`, `SLD_PUBSUB_TOPIC`, `SLD_PUBSUB_CREDENTIALS_JSON` |
| AWS EventBridge | `SLD_EVENTBRIDGE_BUS`, `SLD_EVENTBRIDGE_REGION` |

Un deployment también puede tener su propio webhook: defínelo al editar el deployment.

## Qué se envía

```json
{
  "event": "deployment.apply.succeeded",
  "source": "sld",
  "action": "apply",
  "status": "succeeded",
  "task_id": "...",
  "timestamp": "...",
  "deployment": {
    "id": 31, "name": "network", "squad": "platform",
    "environment": "dev", "stack_name": "gcp_vpc"
  }
}
```

`squad` es el proyecto.

## Conviene saber

- Con `SLD_WEBHOOK_HMAC_SECRET`, cada webhook lleva `X-SLD-Signature: sha256=...`, el HMAC del cuerpo. Compruébalo antes de fiarte del mensaje.
- Los webhooks a direcciones privadas o internas se rechazan, y no se siguen las redirecciones.
- El evento de un job terminado se envía cuando algo lee su estado, por ejemplo la página del deployment.
- La entrega es de mejor esfuerzo: un destino que falla no se reintenta, y nunca detiene el deployment.
