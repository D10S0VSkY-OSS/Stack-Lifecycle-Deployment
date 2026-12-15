# Kubernetes

Un chart de Helm instala cualquiera de las dos ediciones en Kubernetes 1.24 o posterior. Necesita una storage class para sus volúmenes.

## Instalación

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

Después crea el administrador y abre el portal:

```sh
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py
kubectl -n cloudstack port-forward svc/cloudstack-web 3110:3100
```

Abre <http://localhost:3110> y continúa con los [primeros pasos](first-steps.md).

> Crea el Secret una sola vez y haz copia de seguridad. El chart no genera claves, porque una clave del vault que cambiara en una actualización dejaría ilegibles las credenciales guardadas.

## Exponlo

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

Los logs en vivo y el asistente envían sus respuestas en streaming: desactiva el response buffering en tu ingress y dale un timeout de lectura de varios minutos.

## Usa tu propia base de datos, Redis o bucket

El chart ejecuta su propio Postgres y Redis para que funcione a la primera. En producción, usa los que ya operas:

```yaml
postgres: {enabled: false, host: db.internal, user: cloudstack, database: cloudstack}
redis: {enabled: false, host: redis.internal}
remoteState:
  backend: s3
  extraEnv: {SLD_BUCKET: my-states, AWS_DEFAULT_REGION: eu-west-1}
  serviceAccountAnnotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::111122223333:role/cloudstack-states
```

La contraseña de la base de datos es la clave `SLD_PG_PASSWORD` de tu Secret. Redis debe responder en el puerto 6379 sin contraseña ni TLS, así que mantenlo en una red privada.

## Values que conviene conocer

| Value | Por defecto | Qué hace |
| --- | --- | --- |
| `worker.replicas` | 1 (Pro: 2) | Cuántos workers ejecutan jobs |
| `worker.concurrency` | 4 | Jobs a la vez en cada worker |
| `worker.terminationGracePeriodSeconds` | 1800 | Tiempo que tiene un apply en curso para terminar cuando se reemplaza su pod |
| `api.extraEnv`, `api.extraEnvFrom` | vacío | [Configuración](configuration.md), por ejemplo single sign-on |
| `networkPolicy.enabled` | `true` | Solo la plataforma llega a OPA, Redis, RabbitMQ y Postgres |

La API tiene una sola réplica, porque migra la base de datos al arrancar. Todos los values están en [`values.yaml`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/deploy/helm/cloudstack/values.yaml).

## Actualizar y desinstalar

Haz un backup de la base de datos y ejecuta `helm upgrade` con los mismos values. `helm uninstall` deja los volúmenes: los states de Terraform están en `cloudstack-states`, y borrarlo hace perder el rastro de todo lo que desplegaste.
