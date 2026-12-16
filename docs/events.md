# Events and webhooks

Stack Lifecycle Deployment can tell other systems when a deployment starts, succeeds or fails. It covers apply, destroy, plan and drift, and it is off by default.

## Turn it on

In **Settings → Eventing**, set `SLD_EVENTING_ENABLED` to `true` and fill in the places you want to notify:

| Destination | Settings |
| --- | --- |
| Webhook for every deployment | `SLD_WEBHOOK_DEFAULT_URL` |
| Apache Kafka | `SLD_KAFKA_BOOTSTRAP_SERVERS`, `SLD_KAFKA_TOPIC` and, if it asks for them, the security protocol and SASL user |
| Google Cloud Pub/Sub | `SLD_PUBSUB_PROJECT`, `SLD_PUBSUB_TOPIC`, `SLD_PUBSUB_CREDENTIALS_JSON` |
| AWS EventBridge | `SLD_EVENTBRIDGE_BUS`, `SLD_EVENTBRIDGE_REGION` |

A deployment can also have its own webhook: set it when you edit the deployment.

## What is sent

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

`squad` is the project.

## Good to know

- With `SLD_WEBHOOK_HMAC_SECRET`, each webhook carries `X-SLD-Signature: sha256=...`, the HMAC of the body. Check it before you trust the message.
- Webhooks to private or internal addresses are refused, and redirects are not followed.
- The event for a finished job is sent when something reads its status, such as the deployment's page.
- Delivery is best effort: a destination that fails is not tried again, and it never stops the deployment.
