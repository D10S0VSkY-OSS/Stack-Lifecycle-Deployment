# Events and webhooks

Stack Lifecycle Deployment can tell other systems when a deployment starts, succeeds or fails. It covers apply, destroy, plan and drift. Other systems can also call it to run an action.

## Webhooks

Under **Integrations → Webhooks** each workspace has its own. You need permission to manage integrations.

### We notify

Give a public `https` address and choose the events: deployment started, succeeded or failed, drift detected, workflow finished. The platform then sends a `POST` with these headers:

| Header | Content |
| --- | --- |
| `X-SLD-Event` | The event, such as `deployment.apply.succeeded` |
| `X-SLD-Delivery` | The id of this delivery. It is the same on every retry, so you can ignore repeats |
| `X-SLD-Timestamp` | When it was signed, in Unix seconds |
| `X-SLD-Signature` | `sha256=` and the HMAC-SHA256 of `timestamp.body`, made with the secret you got when you created it |

Check the signature over the bytes you receive, and refuse old timestamps:

```python
expected = "sha256=" + hmac.new(secret, timestamp + b"." + body, hashlib.sha256).hexdigest()
ok = hmac.compare_digest(expected, signature) and abs(time.time() - int(timestamp)) < 300
```

Any answer outside `2xx` counts as a failure. It is tried again after 1 minute, 5 minutes, 30 minutes, 2 hours and 8 hours. The history shows each delivery for 30 days, and you can send it again from there.

### Destinations

A webhook is one of the places events can go. All of them share the events, the retries, the history and the test button.

| Destination | What it asks for |
| --- | --- |
| Webhook | An `https` address and, if you want, up to 10 headers of your own, such as the receiver's token |
| Apache Kafka | Servers and topic. Optionally a user and password (`PLAIN` or `SCRAM`) |
| Google Cloud Pub/Sub | Google Cloud project, topic and the JSON key of a service account that may publish to it |
| Azure Event Hubs | The connection string of a policy that may send, and the event hub if the string does not name it |
| AWS EventBridge | Region, event bus and the keys of an IAM user with `events:PutEvents` |

**Credentials** are stored encrypted and never shown again. To change a destination, delete it and create it again. The platform never sends with its own cloud identity.

**Kafka on a private network**: the operator lists every broker in `SLD_KAFKA_ALLOWLIST` (`host` or `host:port`, separated by commas). Only those may go without TLS, and a password always needs TLS. Include the addresses the brokers announce: the client connects to them.

**Message format**: leave it empty to get the standard one, or write a JSON object with gaps that each event fills in. This one works for a chat that expects `text`:

{% raw %}
```json
{"text": "{{deployment.name}} in {{deployment.environment}}: {{event}}"}
```
{% endraw %}

Any field under [What is sent](#what-is-sent) can be a gap. One that the event does not have stays empty.

Only a webhook carries `X-SLD-Signature`. The other `X-SLD-` values travel as Kafka headers, Pub/Sub attributes or Event Hubs properties. EventBridge gets the event name as `DetailType`, with `sld` as its source.

### They call us

Create an address that runs one action on a deployment or a workflow, and paste it in the other system with its secret:

```sh
curl -X POST https://your-portal/api/v2/hooks/WORKSPACE/ID \
  -H "Authorization: Bearer $SECRET" \
  -H "Idempotency-Key: build-4711" \
  -H "Content-Type: application/json" \
  -d '{"variables": {"tag": "v2"}}'
```

| Caller | How it proves the secret |
| --- | --- |
| GitHub | Paste the secret in the webhook and choose `application/json`. It signs with `X-Hub-Signature-256` |
| GitLab | Paste it as the secret token. It arrives in `X-Gitlab-Token` |
| A script or pipeline | `Authorization: Bearer`, or `X-SLD-Timestamp` and `X-SLD-Signature` as above |

- It runs with the permissions its creator has at that moment, and stops working if that person leaves.
- A call never counts as an approval: a deployment that waits for one is refused.
- With a branch set, calls about other branches are ignored.
- A workflow takes `variables` from the call, but only the names you listed.
- A repeated call with the same id does nothing. GitHub does not sign that id, so prefer `X-SLD-Signature` where you can.
- Limits: 256 KB and 30 calls a minute for each address.

## Platform-wide destinations

These are for the whole platform, and off by default.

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

- With `SLD_WEBHOOK_HMAC_SECRET`, the platform-wide webhook and the one on a deployment carry `X-SLD-Signature: sha256=...`, the HMAC of the body alone. Check it before you trust the message.
- Webhooks to private or internal addresses are refused, and redirects are not followed.
- Platform-wide destinations are best effort: one that fails is not tried again. No destination ever stops a deployment.
