# Eventos y webhooks

Stack Lifecycle Deployment puede avisar a otros sistemas cuando un deployment empieza, termina bien o falla. Cubre apply, destroy, plan y drift. Otros sistemas también pueden llamarla para ejecutar una acción.

## Webhooks

En **Integraciones → Webhooks** cada workspace tiene los suyos. Hace falta permiso para gestionar integraciones.

### Avisamos

Indica una dirección `https` pública y elige los eventos: deployment iniciado, correcto o fallido, drift detectado, workflow terminado. La plataforma envía un `POST` con estas cabeceras:

| Cabecera | Contenido |
| --- | --- |
| `X-SLD-Event` | El evento, por ejemplo `deployment.apply.succeeded` |
| `X-SLD-Delivery` | El id de esta entrega. Es el mismo en cada reintento, así puedes ignorar las repetidas |
| `X-SLD-Timestamp` | Cuándo se firmó, en segundos Unix |
| `X-SLD-Signature` | `sha256=` y el HMAC-SHA256 de `timestamp.cuerpo`, hecho con el secreto que recibiste al crearlo |

Comprueba la firma sobre los bytes que recibes y rechaza las marcas de tiempo antiguas:

```python
expected = "sha256=" + hmac.new(secret, timestamp + b"." + body, hashlib.sha256).hexdigest()
ok = hmac.compare_digest(expected, signature) and abs(time.time() - int(timestamp)) < 300
```

Cualquier respuesta que no sea `2xx` cuenta como fallo. Se reintenta al cabo de 1 minuto, 5 minutos, 30 minutos, 2 horas y 8 horas. El historial muestra cada entrega durante 30 días, y desde ahí puedes enviarla de nuevo.

### Destinos

Un webhook es uno de los sitios a los que pueden ir los eventos. Todos comparten los eventos, los reintentos, el historial y el botón de prueba.

| Destino | Qué pide |
| --- | --- |
| Webhook | Una dirección `https` y, si quieres, hasta 10 cabeceras propias, como el token del receptor |
| Apache Kafka | Servidores y topic. Opcionalmente, usuario y contraseña (`PLAIN` o `SCRAM`) |
| Google Cloud Pub/Sub | Proyecto de Google Cloud, topic y la clave JSON de una cuenta de servicio que pueda publicar en él |
| Azure Event Hubs | La cadena de conexión de una directiva que pueda enviar, y el event hub si la cadena no lo incluye |
| AWS EventBridge | Región, bus de eventos y las claves de un usuario de IAM con `events:PutEvents` |

**Las credenciales** se guardan cifradas y no se vuelven a mostrar. Para cambiar un destino, bórralo y créalo de nuevo. La plataforma nunca envía con su propia identidad en la nube.

**Kafka en una red privada**: el operador incluye cada broker en `SLD_KAFKA_ALLOWLIST` (`host` o `host:puerto`, separados por comas). Solo esos pueden ir sin TLS, y una contraseña siempre necesita TLS. Incluye las direcciones que anuncian los brokers: el cliente se conecta a ellas.

**Formato del mensaje**: déjalo vacío para recibir el estándar, o escribe un objeto JSON con huecos que cada evento rellena. Este sirve para un chat que espera `text`:

{% raw %}
```json
{"text": "{{deployment.name}} in {{deployment.environment}}: {{event}}"}
```
{% endraw %}

Cualquier campo de [Qué se envía](#qué-se-envía) puede ser un hueco. Si el evento no lo tiene, queda vacío.

Solo un webhook lleva `X-SLD-Signature`. Los demás valores `X-SLD-` viajan como cabeceras de Kafka, atributos de Pub/Sub o propiedades de Event Hubs. EventBridge recibe el nombre del evento como `DetailType`, con `sld` como origen.

### Nos llaman

Crea una dirección que ejecute una acción en un deployment o un workflow, y pégala en el otro sistema con su secreto:

```sh
curl -X POST https://tu-portal/api/v2/hooks/WORKSPACE/ID \
  -H "Authorization: Bearer $SECRET" \
  -H "Idempotency-Key: build-4711" \
  -H "Content-Type: application/json" \
  -d '{"variables": {"tag": "v2"}}'
```

| Quién llama | Cómo demuestra el secreto |
| --- | --- |
| GitHub | Pega el secreto en el webhook y elige `application/json`. Firma con `X-Hub-Signature-256` |
| GitLab | Pégalo como token secreto. Llega en `X-Gitlab-Token` |
| Un script o pipeline | `Authorization: Bearer`, o `X-SLD-Timestamp` y `X-SLD-Signature` como arriba |

- Se ejecuta con los permisos que tiene en ese momento quien la creó, y deja de funcionar si esa persona se va.
- Una llamada nunca cuenta como aprobación: si el deployment espera una, se rechaza.
- Si defines una rama, se ignoran las llamadas sobre otras.
- Un workflow acepta `variables` de la llamada, pero solo los nombres que indicaste.
- Una llamada repetida con el mismo id no hace nada. GitHub no firma ese id, así que usa `X-SLD-Signature` cuando puedas.
- Límites: 256 KB y 30 llamadas por minuto para cada dirección.

## Destinos de toda la plataforma

Son para la plataforma entera y vienen desactivados.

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

- Con `SLD_WEBHOOK_HMAC_SECRET`, el webhook de toda la plataforma y el propio de un deployment llevan `X-SLD-Signature: sha256=...`, el HMAC solo del cuerpo. Compruébalo antes de fiarte del mensaje.
- Los webhooks a direcciones privadas o internas se rechazan, y no se siguen las redirecciones.
- Los destinos de toda la plataforma son de mejor esfuerzo: si uno falla, no se reintenta. Ningún destino detiene un deployment.
