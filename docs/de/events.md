# Events und Webhooks

Stack Lifecycle Deployment kann andere Systeme informieren, wenn ein Deployment startet, erfolgreich ist oder fehlschlägt. Es deckt Apply, Destroy, Plan und Drift ab. Andere Systeme können es auch aufrufen, um eine Aktion auszuführen.

## Webhooks

Unter **Integrationen → Webhooks** hat jeder Workspace seine eigenen. Du brauchst die Berechtigung, Integrationen zu verwalten.

### Wir benachrichtigen

Gib eine öffentliche `https`-Adresse an und wähle die Ereignisse: Deployment gestartet, erfolgreich oder fehlgeschlagen, Drift erkannt, Workflow beendet. Die Plattform sendet dann ein `POST` mit diesen Headern:

| Header | Inhalt |
| --- | --- |
| `X-SLD-Event` | Das Ereignis, etwa `deployment.apply.succeeded` |
| `X-SLD-Delivery` | Die ID dieser Zustellung. Sie bleibt bei jedem Versuch gleich, damit du Wiederholungen ignorieren kannst |
| `X-SLD-Timestamp` | Zeitpunkt der Signatur, in Unix-Sekunden |
| `X-SLD-Signature` | `sha256=` und der HMAC-SHA256 von `timestamp.body`, erstellt mit dem Geheimnis, das du beim Anlegen bekommen hast |

Prüfe die Signatur über die empfangenen Bytes und lehne alte Zeitstempel ab:

```python
expected = "sha256=" + hmac.new(secret, timestamp + b"." + body, hashlib.sha256).hexdigest()
ok = hmac.compare_digest(expected, signature) and abs(time.time() - int(timestamp)) < 300
```

Jede Antwort außerhalb von `2xx` gilt als Fehler. Neue Versuche folgen nach 1 Minute, 5 Minuten, 30 Minuten, 2 Stunden und 8 Stunden. Der Verlauf zeigt jede Zustellung 30 Tage lang, und du kannst sie von dort erneut senden.

### Ziele

Ein Webhook ist einer der Orte, an die Ereignisse gehen können. Alle teilen sich die Ereignisse, die Wiederholungen, den Verlauf und den Testknopf.

| Ziel | Was es braucht |
| --- | --- |
| Webhook | Eine `https`-Adresse und, wenn du willst, bis zu 10 eigene Header, etwa das Token des Empfängers |
| Apache Kafka | Server und Topic. Optional Benutzer und Passwort (`PLAIN` oder `SCRAM`) |
| Google Cloud Pub/Sub | Google-Cloud-Projekt, Topic und der JSON-Schlüssel eines Dienstkontos, das dort veröffentlichen darf |
| Azure Event Hubs | Die Verbindungszeichenfolge einer Richtlinie mit Senderecht und der Event Hub, falls er nicht darin steht |
| AWS EventBridge | Region, Event-Bus und die Schlüssel eines IAM-Benutzers mit `events:PutEvents` |

**Zugangsdaten** werden verschlüsselt gespeichert und nicht wieder angezeigt. Um ein Ziel zu ändern, lösche es und lege es neu an. Die Plattform sendet nie mit ihrer eigenen Cloud-Identität.

**Kafka in einem privaten Netz**: Der Betreiber trägt jeden Broker in `SLD_KAFKA_ALLOWLIST` ein (`host` oder `host:port`, durch Kommas getrennt). Nur diese dürfen ohne TLS laufen, und ein Passwort braucht immer TLS. Nimm auch die Adressen auf, die die Broker ankündigen: Der Client verbindet sich mit ihnen.

**Nachrichtenformat**: Lass es leer, um das Standardformat zu erhalten, oder schreibe ein JSON-Objekt mit Platzhaltern, die jedes Ereignis ausfüllt. Dieses passt zu einem Chat, der `text` erwartet:

{% raw %}
```json
{"text": "{{deployment.name}} in {{deployment.environment}}: {{event}}"}
```
{% endraw %}

Jedes Feld unter [Was gesendet wird](#was-gesendet-wird) kann ein Platzhalter sein. Hat das Ereignis es nicht, bleibt es leer.

Nur ein Webhook trägt `X-SLD-Signature`. Die anderen `X-SLD-`-Werte reisen als Kafka-Header, Pub/Sub-Attribute oder Event-Hubs-Eigenschaften. EventBridge erhält den Namen des Ereignisses als `DetailType`, mit `sld` als Quelle.

### Wir werden aufgerufen

Lege eine Adresse an, die eine Aktion auf einem Deployment oder Workflow ausführt, und trage sie mit ihrem Geheimnis im anderen System ein:

```sh
curl -X POST https://dein-portal/api/v2/hooks/WORKSPACE/ID \
  -H "Authorization: Bearer $SECRET" \
  -H "Idempotency-Key: build-4711" \
  -H "Content-Type: application/json" \
  -d '{"variables": {"tag": "v2"}}'
```

| Aufrufer | So weist er das Geheimnis nach |
| --- | --- |
| GitHub | Trage das Geheimnis im Webhook ein und wähle `application/json`. Es signiert mit `X-Hub-Signature-256` |
| GitLab | Trage es als geheimes Token ein. Es kommt in `X-Gitlab-Token` an |
| Ein Skript oder eine Pipeline | `Authorization: Bearer`, oder `X-SLD-Timestamp` und `X-SLD-Signature` wie oben |

- Die Aktion läuft mit den Berechtigungen, die ihr Ersteller in diesem Moment hat, und die Adresse funktioniert nicht mehr, wenn diese Person geht.
- Ein Aufruf zählt nie als Genehmigung: Wartet das Deployment auf eine, wird er abgelehnt.
- Ist ein Branch gesetzt, werden Aufrufe zu anderen ignoriert.
- Ein Workflow übernimmt `variables` aus dem Aufruf, aber nur die Namen, die du aufgeführt hast.
- Ein wiederholter Aufruf mit derselben ID bewirkt nichts. GitHub signiert diese ID nicht, nutze also `X-SLD-Signature`, wo es geht.
- Grenzen: 256 KB und 30 Aufrufe pro Minute für jede Adresse.

## Ziele für die ganze Plattform

Sie gelten für die ganze Plattform und sind standardmäßig ausgeschaltet.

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

- Mit `SLD_WEBHOOK_HMAC_SECRET` tragen der plattformweite Webhook und der eines Deployments `X-SLD-Signature: sha256=...`, den HMAC nur des Bodys. Prüfe ihn, bevor du der Nachricht vertraust.
- Webhooks an private oder interne Adressen werden abgelehnt, und Redirects werden nicht befolgt.
- Ziele für die ganze Plattform arbeiten nach bestem Bemühen: Schlägt eines fehl, gibt es keinen neuen Versuch. Kein Ziel stoppt je ein Deployment.
