# Eventos e webhooks

O Stack Lifecycle Deployment pode avisar outros sistemas quando um deployment começa, termina com sucesso ou falha. Cobre apply, destroy, plan e drift, e vem desligado por padrão.

## Ative

Em **Definições → Eventing**, defina `SLD_EVENTING_ENABLED` como `true` e preencha os destinos que você quer notificar:

| Destino | Configurações |
| --- | --- |
| Webhook para todo deployment | `SLD_WEBHOOK_DEFAULT_URL` |
| Apache Kafka | `SLD_KAFKA_BOOTSTRAP_SERVERS`, `SLD_KAFKA_TOPIC` e, se ele os exigir, o protocolo de segurança e o usuário SASL |
| Google Cloud Pub/Sub | `SLD_PUBSUB_PROJECT`, `SLD_PUBSUB_TOPIC`, `SLD_PUBSUB_CREDENTIALS_JSON` |
| AWS EventBridge | `SLD_EVENTBRIDGE_BUS`, `SLD_EVENTBRIDGE_REGION` |

Um deployment também pode ter o seu próprio webhook: defina-o ao editar o deployment.

## O que é enviado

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

`squad` é o projeto.

## Bom saber

- Com `SLD_WEBHOOK_HMAC_SECRET`, cada webhook leva `X-SLD-Signature: sha256=...`, o HMAC do corpo. Verifique-o antes de confiar na mensagem.
- Webhooks para endereços privados ou internos são recusados, e redirecionamentos não são seguidos.
- O evento de um job concluído é enviado quando algo lê o status dele, como a página do deployment.
- A entrega é best effort: um destino que falha não é tentado de novo, e isso nunca interrompe o deployment.
