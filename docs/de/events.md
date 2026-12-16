# Events und Webhooks

Stack Lifecycle Deployment kann andere Systeme informieren, wenn ein Deployment startet, erfolgreich ist oder fehlschlägt. Es deckt Apply, Destroy, Plan und Drift ab und ist standardmäßig ausgeschaltet.

## Einschalten

Setze unter **Einstellungen → Eventing** `SLD_EVENTING_ENABLED` auf `true` und trage die Ziele ein, die du benachrichtigen willst:

| Ziel | Einstellungen |
| --- | --- |
| Webhook für jedes Deployment | `SLD_WEBHOOK_DEFAULT_URL` |
| Apache Kafka | `SLD_KAFKA_BOOTSTRAP_SERVERS`, `SLD_KAFKA_TOPIC` und, falls verlangt, das Sicherheitsprotokoll und der SASL-Benutzer |
| Google Cloud Pub/Sub | `SLD_PUBSUB_PROJECT`, `SLD_PUBSUB_TOPIC`, `SLD_PUBSUB_CREDENTIALS_JSON` |
| AWS EventBridge | `SLD_EVENTBRIDGE_BUS`, `SLD_EVENTBRIDGE_REGION` |

Ein Deployment kann auch einen eigenen Webhook haben: Setze ihn, wenn du das Deployment bearbeitest.

## Was gesendet wird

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

`squad` ist das Projekt.

## Gut zu wissen

- Mit `SLD_WEBHOOK_HMAC_SECRET` trägt jeder Webhook `X-SLD-Signature: sha256=...`, den HMAC des Bodys. Prüfe ihn, bevor du der Nachricht vertraust.
- Webhooks an private oder interne Adressen werden abgelehnt, und Redirects werden nicht befolgt.
- Das Event für einen beendeten Job wird gesendet, wenn etwas seinen Status liest, etwa die Seite des Deployments.
- Die Zustellung erfolgt nach bestem Bemühen: Ein Ziel, das fehlschlägt, wird nicht erneut versucht, und es stoppt nie das Deployment.
