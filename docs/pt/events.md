# Eventos e webhooks

O Stack Lifecycle Deployment pode avisar outros sistemas quando um deployment começa, termina com sucesso ou falha. Cobre apply, destroy, plan e drift. Outros sistemas também podem chamá-lo para executar uma ação.

## Webhooks

Em **Integrações → Webhooks** cada workspace tem os seus. É preciso permissão para gerir integrações.

### Nós avisamos

Indique um endereço `https` público e escolha os eventos: deployment iniciado, concluído ou falhado, drift detectado, workflow concluído. A plataforma envia um `POST` com estes cabeçalhos:

| Cabeçalho | Conteúdo |
| --- | --- |
| `X-SLD-Event` | O evento, como `deployment.apply.succeeded` |
| `X-SLD-Delivery` | O id desta entrega. É o mesmo em cada tentativa, para poder ignorar repetições |
| `X-SLD-Timestamp` | Quando foi assinado, em segundos Unix |
| `X-SLD-Signature` | `sha256=` e o HMAC-SHA256 de `timestamp.corpo`, feito com o segredo que recebeu ao criá-lo |

Verifique a assinatura sobre os bytes que recebe e recuse horas antigas:

```python
expected = "sha256=" + hmac.new(secret, timestamp + b"." + body, hashlib.sha256).hexdigest()
ok = hmac.compare_digest(expected, signature) and abs(time.time() - int(timestamp)) < 300
```

Qualquer resposta fora de `2xx` conta como falha. Há novas tentativas após 1 minuto, 5 minutos, 30 minutos, 2 horas e 8 horas. O histórico mostra cada entrega durante 30 dias, e dali pode enviá-la de novo.

### Destinos

Um webhook é um dos lugares para onde os eventos podem ir. Todos partilham os eventos, as novas tentativas, o histórico e o botão de teste.

| Destino | O que pede |
| --- | --- |
| Webhook | Um endereço `https` e, se você quiser, até 10 cabeçalhos próprios, como o token do receptor |
| Apache Kafka | Servidores e topic. Opcionalmente, usuário e senha (`PLAIN` ou `SCRAM`) |
| Google Cloud Pub/Sub | Projeto do Google Cloud, topic e a chave JSON de uma conta de serviço que possa publicar nele |
| Azure Event Hubs | A string de conexão de uma política que possa enviar, e o event hub se a string não o indicar |
| AWS EventBridge | Região, barramento de eventos e as chaves de um usuário do IAM com `events:PutEvents` |

**As credenciais** são guardadas criptografadas e não voltam a ser mostradas. Para mudar um destino, apague-o e crie-o de novo. A plataforma nunca envia com a sua própria identidade na nuvem.

**Kafka numa rede privada**: o operador inclui cada broker em `SLD_KAFKA_ALLOWLIST` (`host` ou `host:porta`, separados por vírgulas). Só esses podem ir sem TLS, e uma senha precisa sempre de TLS. Inclua os endereços que os brokers anunciam: o cliente se conecta a eles.

**Formato da mensagem**: deixe vazio para receber o padrão, ou escreva um objeto JSON com espaços que cada evento preenche. Este serve para um chat que espera `text`:

{% raw %}
```json
{"text": "{{deployment.name}} in {{deployment.environment}}: {{event}}"}
```
{% endraw %}

Qualquer campo de [O que é enviado](#o-que-é-enviado) pode ser um espaço. Se o evento não o tiver, fica vazio.

Só um webhook leva `X-SLD-Signature`. Os outros valores `X-SLD-` viajam como cabeçalhos do Kafka, atributos do Pub/Sub ou propriedades do Event Hubs. O EventBridge recebe o nome do evento como `DetailType`, com `sld` como origem.

### Chamam-nos

Crie um endereço que execute uma ação num deployment ou num workflow, e cole-o no outro sistema com o seu segredo:

```sh
curl -X POST https://o-seu-portal/api/v2/hooks/WORKSPACE/ID \
  -H "Authorization: Bearer $SECRET" \
  -H "Idempotency-Key: build-4711" \
  -H "Content-Type: application/json" \
  -d '{"variables": {"tag": "v2"}}'
```

| Quem chama | Como prova o segredo |
| --- | --- |
| GitHub | Cole o segredo no webhook e escolha `application/json`. Assina com `X-Hub-Signature-256` |
| GitLab | Cole-o como token secreto. Chega em `X-Gitlab-Token` |
| Um script ou pipeline | `Authorization: Bearer`, ou `X-SLD-Timestamp` e `X-SLD-Signature` como acima |

- Executa com as permissões que quem o criou tem nesse momento, e deixa de funcionar se essa pessoa sair.
- Uma chamada nunca conta como aprovação: se o deployment espera uma, é recusada.
- Se definir um branch, as chamadas sobre outros são ignoradas.
- Um workflow aceita `variables` da chamada, mas só os nomes que indicou.
- Uma chamada repetida com o mesmo id não faz nada. O GitHub não assina esse id, por isso prefira `X-SLD-Signature` quando puder.
- Limites: 256 KB e 30 chamadas por minuto para cada endereço.

## Destinos de toda a plataforma

São para a plataforma inteira e vêm desligados.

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

- Com `SLD_WEBHOOK_HMAC_SECRET`, o webhook de toda a plataforma e o de um deployment levam `X-SLD-Signature: sha256=...`, o HMAC só do corpo. Verifique-o antes de confiar na mensagem.
- Webhooks para endereços privados ou internos são recusados, e redirecionamentos não são seguidos.
- Os destinos de toda a plataforma são best effort: se um falha, não é tentado de novo. Nenhum destino interrompe um deployment.
