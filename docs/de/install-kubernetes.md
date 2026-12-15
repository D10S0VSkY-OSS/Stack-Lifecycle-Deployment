# Kubernetes

Ein Helm-Chart installiert beide Editionen auf Kubernetes 1.24 oder neuer. Es braucht eine Storage Class für seine Volumes.

## Installation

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

Lege dann den Administrator an und öffne das Portal:

```sh
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py
kubectl -n cloudstack port-forward svc/cloudstack-web 3110:3100
```

Öffne <http://localhost:3110> und mach mit den [ersten Schritten](first-steps.md) weiter.

> Erstelle das Secret einmal und sichere es. Das Chart erzeugt keine Keys, denn ein Vault-Key, der sich bei einem Upgrade ändert, würde die gespeicherten Zugangsdaten unlesbar machen.

## Von außen erreichbar machen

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

Live-Logs und der Assistent streamen ihre Antworten: Schalte das Response Buffering in deinem Ingress aus und gib ihm ein Read-Timeout von einigen Minuten.

## Eigene Datenbank, eigenes Redis oder eigenen Bucket nutzen

Das Chart betreibt sein eigenes Postgres und Redis, damit es auf Anhieb funktioniert. Nutze in Produktion die, die du ohnehin betreibst:

```yaml
postgres: {enabled: false, host: db.internal, user: cloudstack, database: cloudstack}
redis: {enabled: false, host: redis.internal}
remoteState:
  backend: s3
  extraEnv: {SLD_BUCKET: my-states, AWS_DEFAULT_REGION: eu-west-1}
  serviceAccountAnnotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::111122223333:role/cloudstack-states
```

Das Datenbankpasswort ist der Key `SLD_PG_PASSWORD` deines Secrets. Redis muss auf Port 6379 ohne Passwort und TLS antworten, halte es also in einem privaten Netzwerk.

## Wichtige Values

| Value | Standard | Was er bewirkt |
| --- | --- | --- |
| `worker.replicas` | 1 (Pro: 2) | Wie viele Worker Jobs ausführen |
| `worker.concurrency` | 4 | Jobs gleichzeitig in jedem Worker |
| `worker.terminationGracePeriodSeconds` | 1800 | Zeit, die ein laufendes Apply zum Beenden hat, wenn sein Pod ersetzt wird |
| `api.extraEnv`, `api.extraEnvFrom` | leer | [Konfiguration](configuration.md), etwa Single Sign-on |
| `networkPolicy.enabled` | `true` | Nur die Plattform erreicht OPA, Redis, RabbitMQ und Postgres |

Die API hat ein Replikat, weil sie die Datenbank beim Start migriert. Alle Values stehen in [`values.yaml`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/deploy/helm/cloudstack/values.yaml).

## Upgrade und Deinstallation

Sichere die Datenbank und führe dann `helm upgrade` mit denselben Values aus. `helm uninstall` lässt die Volumes bestehen: Die Terraform-States liegen in `cloudstack-states`, und wer es löscht, verliert den Überblick über alles, was er deployt hat.
