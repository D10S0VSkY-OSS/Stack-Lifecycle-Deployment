# Événements et webhooks

Stack Lifecycle Deployment peut prévenir d'autres systèmes lorsqu'un deployment démarre, réussit ou échoue. Il couvre apply, destroy, plan et drift, et il est désactivé par défaut.

## L'activer

Dans **Configuration → Eventing**, définissez `SLD_EVENTING_ENABLED` à `true` et renseignez les destinations à notifier :

| Destination | Paramètres |
| --- | --- |
| Webhook pour chaque deployment | `SLD_WEBHOOK_DEFAULT_URL` |
| Apache Kafka | `SLD_KAFKA_BOOTSTRAP_SERVERS`, `SLD_KAFKA_TOPIC` et, s'il les demande, le protocole de sécurité et l'utilisateur SASL |
| Google Cloud Pub/Sub | `SLD_PUBSUB_PROJECT`, `SLD_PUBSUB_TOPIC`, `SLD_PUBSUB_CREDENTIALS_JSON` |
| AWS EventBridge | `SLD_EVENTBRIDGE_BUS`, `SLD_EVENTBRIDGE_REGION` |

Un deployment peut aussi avoir son propre webhook : définissez-le en modifiant le deployment.

## Ce qui est envoyé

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

`squad` est le projet.

## Bon à savoir

- Avec `SLD_WEBHOOK_HMAC_SECRET`, chaque webhook porte `X-SLD-Signature: sha256=...`, le HMAC du corps. Vérifiez-le avant de faire confiance au message.
- Les webhooks vers des adresses privées ou internes sont refusés, et les redirections ne sont pas suivies.
- L'événement d'un job terminé est envoyé lorsque quelque chose lit son statut, comme la page du deployment.
- La livraison se fait au mieux : une destination en échec n'est pas retentée, et elle n'arrête jamais le deployment.
