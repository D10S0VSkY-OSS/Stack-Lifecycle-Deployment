# Événements et webhooks

Stack Lifecycle Deployment peut prévenir d'autres systèmes lorsqu'un deployment démarre, réussit ou échoue. Il couvre apply, destroy, plan et drift. D'autres systèmes peuvent aussi l'appeler pour exécuter une action.

## Webhooks

Sous **Intégrations → Webhooks**, chaque workspace a les siens. Il faut l'autorisation de gérer les intégrations.

### Nous prévenons

Indiquez une adresse `https` publique et choisissez les événements : deployment démarré, réussi ou échoué, dérive détectée, workflow terminé. La plateforme envoie un `POST` avec ces en-têtes :

| En-tête | Contenu |
| --- | --- |
| `X-SLD-Event` | L'événement, par exemple `deployment.apply.succeeded` |
| `X-SLD-Delivery` | L'id de cette livraison. Il reste le même à chaque tentative, pour ignorer les doublons |
| `X-SLD-Timestamp` | Le moment de la signature, en secondes Unix |
| `X-SLD-Signature` | `sha256=` et le HMAC-SHA256 de `timestamp.corps`, fait avec le secret reçu à la création |

Vérifiez la signature sur les octets reçus et refusez les horodatages anciens :

```python
expected = "sha256=" + hmac.new(secret, timestamp + b"." + body, hashlib.sha256).hexdigest()
ok = hmac.compare_digest(expected, signature) and abs(time.time() - int(timestamp)) < 300
```

Toute réponse autre que `2xx` compte comme un échec. Une nouvelle tentative a lieu après 1 minute, 5 minutes, 30 minutes, 2 heures et 8 heures. L'historique montre chaque livraison pendant 30 jours, et permet de la renvoyer.

### Destinations

Un webhook est l'un des endroits où peuvent aller les événements. Tous partagent les événements, les nouvelles tentatives, l'historique et le bouton de test.

| Destination | Ce qu'elle demande |
| --- | --- |
| Webhook | Une adresse `https` et, si vous le souhaitez, jusqu'à 10 en-têtes à vous, comme le jeton du destinataire |
| Apache Kafka | Serveurs et topic. En option, un utilisateur et un mot de passe (`PLAIN` ou `SCRAM`) |
| Google Cloud Pub/Sub | Projet Google Cloud, topic et clé JSON d'un compte de service autorisé à y publier |
| Azure Event Hubs | La chaîne de connexion d'une stratégie autorisée à envoyer, et l'event hub si la chaîne ne l'indique pas |
| AWS EventBridge | Région, bus d'événements et clés d'un utilisateur IAM avec `events:PutEvents` |

**Les identifiants** sont stockés chiffrés et ne sont plus affichés. Pour modifier une destination, supprimez-la et recréez-la. La plateforme n'envoie jamais avec sa propre identité cloud.

**Kafka sur un réseau privé** : l'opérateur indique chaque broker dans `SLD_KAFKA_ALLOWLIST` (`hôte` ou `hôte:port`, séparés par des virgules). Seuls ceux-là peuvent se passer de TLS, et un mot de passe exige toujours TLS. Ajoutez les adresses que les brokers annoncent : le client s'y connecte.

**Format du message** : laissez-le vide pour recevoir le format standard, ou écrivez un objet JSON avec des emplacements que chaque événement remplit. Celui-ci convient à un chat qui attend `text` :

{% raw %}
```json
{"text": "{{deployment.name}} in {{deployment.environment}}: {{event}}"}
```
{% endraw %}

Tout champ de [Ce qui est envoyé](#ce-qui-est-envoyé) peut être un emplacement. Si l'événement ne l'a pas, il reste vide.

Seul un webhook porte `X-SLD-Signature`. Les autres valeurs `X-SLD-` voyagent comme en-têtes Kafka, attributs Pub/Sub ou propriétés Event Hubs. EventBridge reçoit le nom de l'événement comme `DetailType`, avec `sld` comme source.

### On nous appelle

Créez une adresse qui exécute une action sur un deployment ou un workflow, et collez-la dans l'autre système avec son secret :

```sh
curl -X POST https://votre-portail/api/v2/hooks/WORKSPACE/ID \
  -H "Authorization: Bearer $SECRET" \
  -H "Idempotency-Key: build-4711" \
  -H "Content-Type: application/json" \
  -d '{"variables": {"tag": "v2"}}'
```

| Appelant | Comment il prouve le secret |
| --- | --- |
| GitHub | Collez le secret dans le webhook et choisissez `application/json`. Il signe avec `X-Hub-Signature-256` |
| GitLab | Collez-le comme jeton secret. Il arrive dans `X-Gitlab-Token` |
| Un script ou un pipeline | `Authorization: Bearer`, ou `X-SLD-Timestamp` et `X-SLD-Signature` comme ci-dessus |

- L'action s'exécute avec les autorisations qu'a son créateur à ce moment-là, et l'adresse cesse de fonctionner si cette personne part.
- Un appel ne compte jamais comme une approbation : si le deployment en attend une, il est refusé.
- Si une branche est définie, les appels sur les autres sont ignorés.
- Un workflow accepte les `variables` de l'appel, mais seulement les noms que vous avez listés.
- Un appel répété avec le même id ne fait rien. GitHub ne signe pas cet id : préférez `X-SLD-Signature` quand c'est possible.
- Limites : 256 Ko et 30 appels par minute pour chaque adresse.

## Destinations de toute la plateforme

Elles valent pour toute la plateforme et sont désactivées par défaut.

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

- Avec `SLD_WEBHOOK_HMAC_SECRET`, le webhook de toute la plateforme et celui d'un deployment portent `X-SLD-Signature: sha256=...`, le HMAC du corps seul. Vérifiez-le avant de faire confiance au message.
- Les webhooks vers des adresses privées ou internes sont refusés, et les redirections ne sont pas suivies.
- Les destinations de toute la plateforme fonctionnent au mieux : en cas d'échec, pas de nouvelle tentative. Aucune destination n'arrête un deployment.
