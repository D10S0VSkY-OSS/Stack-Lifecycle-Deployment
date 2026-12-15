# Kubernetes

A Helm chart installs either edition on Kubernetes 1.24 or later. It needs a storage class for its volumes.

## Install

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

Then create the administrator and open the portal:

```sh
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py
kubectl -n cloudstack port-forward svc/cloudstack-web 3110:3100
```

Open <http://localhost:3110> and continue with [first steps](first-steps.md).

> Create the Secret once and back it up. The chart does not generate keys, because a vault key that changed on an upgrade would leave the stored credentials unreadable.

## Expose it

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

Live logs and the assistant stream their answers: turn response buffering off in your ingress and give it a read timeout of some minutes.

## Use your own database, Redis or bucket

The chart runs its own Postgres and Redis so that it works on the first try. In production, use the ones you already operate:

```yaml
postgres: {enabled: false, host: db.internal, user: cloudstack, database: cloudstack}
redis: {enabled: false, host: redis.internal}
remoteState:
  backend: s3
  extraEnv: {SLD_BUCKET: my-states, AWS_DEFAULT_REGION: eu-west-1}
  serviceAccountAnnotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::111122223333:role/cloudstack-states
```

The database password is the key `SLD_PG_PASSWORD` of your Secret. Redis must answer on port 6379 without password or TLS, so keep it on a private network.

## Values worth knowing

| Value | Default | What it does |
| --- | --- | --- |
| `worker.replicas` | 1 (Pro: 2) | How many workers run jobs |
| `worker.concurrency` | 4 | Jobs at a time in each worker |
| `worker.terminationGracePeriodSeconds` | 1800 | Time a running apply has to finish when its pod is replaced |
| `api.extraEnv`, `api.extraEnvFrom` | empty | [Configuration](configuration.md), such as single sign-on |
| `networkPolicy.enabled` | `true` | Only the platform reaches OPA, Redis, RabbitMQ and Postgres |

The API has one replica, because it migrates the database when it starts. Every value is in [`values.yaml`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/deploy/helm/cloudstack/values.yaml).

## Upgrade and uninstall

Back up the database, then run `helm upgrade` with the same values. `helm uninstall` leaves the volumes: the Terraform states are in `cloudstack-states`, and deleting it loses track of everything you deployed.
