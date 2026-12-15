# Kubernetes

Um chart Helm instala qualquer uma das edições no Kubernetes 1.24 ou posterior. Ele precisa de uma storage class para os seus volumes.

## Instalação

```sh
git clone https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment.git
cd Stack-Lifecycle-Deployment/deploy/helm

kubectl create namespace cloudstack
./create-secret.sh cloudstack-secrets | kubectl -n cloudstack create -f -

# Light
helm install cloudstack ./cloudstack -n cloudstack \
  --set secrets.existingSecret=cloudstack-secrets

# Pro
helm install cloudstack ./cloudstack -n cloudstack -f cloudstack/values-pro.yaml \
  --set secrets.existingSecret=cloudstack-secrets
```

Depois crie o administrador e abra o portal:

```sh
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py
kubectl -n cloudstack port-forward svc/cloudstack-web 3110:3100
```

Abra <http://localhost:3110> e continue com os [primeiros passos](first-steps.md).

> Crie o Secret uma única vez e faça backup dele. O chart não gera chaves, porque uma chave do vault que mudasse em um upgrade deixaria as credenciais guardadas ilegíveis.

## Exponha-o

```yaml
# my-values.yaml
publicUrl: https://cloudstack.example.com
secrets: {existingSecret: cloudstack-secrets}
ingress:
  enabled: true
  className: nginx
  host: cloudstack.example.com
  tlsSecret: cloudstack-tls
```

Os logs ao vivo e o assistente transmitem as respostas em streaming: desative o response buffering no seu ingress e dê a ele um read timeout de alguns minutos.

## Use seu próprio banco de dados, Redis ou bucket

O chart roda o seu próprio Postgres e Redis para funcionar de primeira. Em produção, use os que você já opera:

```yaml
postgres: {enabled: false, host: db.internal, user: cloudstack, database: cloudstack}
redis: {enabled: false, host: redis.internal}
remoteState:
  backend: s3
  extraEnv: {SLD_BUCKET: my-states, AWS_DEFAULT_REGION: eu-west-1}
  serviceAccountAnnotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::111122223333:role/cloudstack-states
```

A senha do banco de dados é a chave `SLD_PG_PASSWORD` do seu Secret. O Redis precisa responder na porta 6379 sem senha nem TLS, então mantenha-o em uma rede privada.

## Values que vale conhecer

| Value | Padrão | O que faz |
| --- | --- | --- |
| `worker.replicas` | 1 (Pro: 2) | Quantos workers rodam jobs |
| `worker.concurrency` | 4 | Jobs ao mesmo tempo em cada worker |
| `worker.terminationGracePeriodSeconds` | 1800 | Tempo que um apply em execução tem para terminar quando o pod dele é substituído |
| `api.extraEnv`, `api.extraEnvFrom` | vazio | [Configuração](configuration.md), como o single sign-on |
| `networkPolicy.enabled` | `true` | Apenas a plataforma acessa o OPA, o Redis, o RabbitMQ e o Postgres |

A API tem uma réplica, porque ela migra o banco de dados ao iniciar. Todos os values estão no [`values.yaml`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/deploy/helm/cloudstack/values.yaml).

## Upgrade e desinstalação

Faça backup do banco de dados e depois rode `helm upgrade` com os mesmos values. O `helm uninstall` deixa os volumes: os states do Terraform estão em `cloudstack-states`, e apagá-lo faz você perder o rastro de tudo o que implantou.
