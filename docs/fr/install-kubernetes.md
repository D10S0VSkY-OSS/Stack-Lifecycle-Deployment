# Kubernetes

Un chart Helm installe l'une ou l'autre édition sur Kubernetes 1.24 ou une version ultérieure. Il a besoin d'une storage class pour ses volumes.

## Installer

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

Créez ensuite l'administrateur et ouvrez le portail :

```sh
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py
kubectl -n cloudstack port-forward svc/cloudstack-web 3110:3100
```

Ouvrez <http://localhost:3110> et poursuivez avec [premiers pas](first-steps.md).

> Créez le Secret une seule fois et sauvegardez-le. Le chart ne génère pas de clés, car une clé de vault modifiée lors d'une mise à niveau rendrait illisibles les identifiants stockés.

## L'exposer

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

Les logs en direct et l'assistant diffusent leurs réponses en streaming : désactivez le buffering des réponses dans votre ingress et donnez-lui un read timeout de quelques minutes.

## Utiliser votre propre base de données, Redis ou bucket

Le chart fait tourner son propre Postgres et son propre Redis pour que tout fonctionne du premier coup. En production, utilisez ceux que vous exploitez déjà :

```yaml
postgres: {enabled: false, host: db.internal, user: cloudstack, database: cloudstack}
redis: {enabled: false, host: redis.internal}
remoteState:
  backend: s3
  extraEnv: {SLD_BUCKET: my-states, AWS_DEFAULT_REGION: eu-west-1}
  serviceAccountAnnotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::111122223333:role/cloudstack-states
```

Le mot de passe de la base de données est la clé `SLD_PG_PASSWORD` de votre Secret. Redis doit répondre sur le port 6379 sans mot de passe ni TLS : gardez-le donc sur un réseau privé.

## Valeurs à connaître

| Valeur | Par défaut | Ce qu'elle fait |
| --- | --- | --- |
| `worker.replicas` | 1 (Pro : 2) | Combien de workers exécutent des jobs |
| `worker.concurrency` | 4 | Jobs simultanés dans chaque worker |
| `worker.terminationGracePeriodSeconds` | 1800 | Temps dont dispose un apply en cours pour se terminer quand son pod est remplacé |
| `api.extraEnv`, `api.extraEnvFrom` | vide | [Configuration](configuration.md), comme l'authentification unique (SSO) |
| `networkPolicy.enabled` | `true` | Seule la plateforme atteint OPA, Redis, RabbitMQ et Postgres |

L'API a un seul réplica, car elle migre la base de données au démarrage. Toutes les valeurs sont dans [`values.yaml`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/deploy/helm/cloudstack/values.yaml).

## Mettre à niveau et désinstaller

Sauvegardez la base de données, puis lancez `helm upgrade` avec les mêmes values. `helm uninstall` laisse les volumes : les states Terraform sont dans `cloudstack-states`, et le supprimer fait perdre la trace de tout ce que vous avez déployé.
