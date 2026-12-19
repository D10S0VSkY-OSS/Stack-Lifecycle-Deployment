# Configuración

Todo es una variable de entorno. Los instaladores definen lo necesario; el resto es opcional.

## Dónde definirlas

| Instalación | API y scheduler | Worker |
| --- | --- | --- |
| Docker Compose | `environment` de `api` y `schedule` en `compose.override.yaml` | `environment` de `worker` |
| Kubernetes | `api.extraEnv`, o `api.extraEnvFrom` para un Secret | `worker.extraEnv` |
| Terraform | `api_env` | Edita `deploy/terraform/platform` |

## Secretos

| Variable | La usan | Qué protege |
| --- | --- | --- |
| `SLD_SECRET_VAULT` | api, schedule, worker, scanner | Las credenciales cloud y las conexiones personales a modelos. **No la cambies nunca.** |
| `SLD_SECRET_KEY` | api, schedule, worker | Las sesiones. Un valor nuevo cierra la sesión de todo el mundo. |
| `SLD_REMOTE_STATE_TOKEN` | api, schedule, remote-state | El acceso de la API a los states |
| `SLD_STATE_TOKEN_KEY` | api, schedule, remote-state | El token que recibe cada job, válido solo para su propio state |
| `SLD_MCP_DELEGATION_KEY` | api, schedule, mcp | La prueba de a quién lee el asistente |

La plataforma no arranca con un secreto ausente, corto o muy conocido.

## Acceder a servidores privados

La plataforma se niega a conectarse a direcciones privadas, para que nadie pueda usarla para explorar tu red. Lista las que quieras permitir:

| Variable | Ejemplo | Abre |
| --- | --- | --- |
| `SLD_KUBE_API_ALLOWLIST` | `10.0.0.5:6443` | Servidores de la API de Kubernetes |
| `SLD_SSH_HOST_ALLOWLIST` | `10.0.1.20` | Servidores SSH |
| `SLD_VSPHERE_HOST_ALLOWLIST` | `vcenter.corp.local` | vCenters |
| `SLD_GIT_TRUSTED_HOSTS` | `git.corp.local` | Servidores Git por `git://` |

Define la misma lista en la API y en el worker.

## Dónde se guardan los states de Terraform

`SLD_STORAGE_BACKEND` en remote-state:

| Valor | Define también |
| --- | --- |
| `local` | Nada: un volumen en `/data` |
| `s3` | `SLD_BUCKET`, `AWS_DEFAULT_REGION` y un rol o claves |
| `gcp` | `SLD_BUCKET` y una service account |
| `azure` | `SLD_CONTAINER`, `AZURE_STORAGE_CONNECTION_STRING` |
| `mongodb` | `MONGODB_URL`, `MONGODB_USER`, `MONGODB_PASSWD`: para instalaciones que ya lo usan |

Cambiar el backend no mueve los states. Cópialos antes, o el siguiente plan querrá crearlo todo de nuevo.

## Coste de los planes

Por defecto, el coste de un plan sale de una tabla interna pequeña. Para usar precios de lista reales de AWS, Azure y Google Cloud, define esto en la API o en Ajustes:

| Variable | Valor |
| --- | --- |
| `SLD_COST_ESTIMATOR` | `price-api` |
| `SLD_PRICE_API_URL` | La dirección de una API de precios compatible con Infracost: `https://…`, o el nombre de un servicio en una red interna |
| `SLD_PRICE_API_KEY` | Su clave |

El worker lee el plan y solo pide precios, así que el plan no sale de tus servidores. Si la API de precios falla, se usa la tabla interna. Admite planes de Terraform, OpenTofu y Terragrunt; con `SLD_JOB_RUNNER=container` se usa la tabla interna.

## Límites

| Variable | Por defecto | Qué es |
| --- | --- | --- |
| `SLD_DEPLOY_TMOUT` | `7200` | Segundos que puede durar un job |
| `SLD_GIT_TMOUT` | `60` | Segundos para clonar un repositorio |
| `SLD_MCP_TOKEN_DAYS` | `90` | Vida de un token MCP personal |
