# Configuration

Tout passe par des variables d'environnement. Les installeurs définissent ce qui est nécessaire ; le reste est facultatif.

## Où les définir

| Installation | API et scheduler | Worker |
| --- | --- | --- |
| Docker Compose | `environment` de `api` et `schedule` dans `compose.override.yaml` | `environment` de `worker` |
| Kubernetes | `api.extraEnv`, ou `api.extraEnvFrom` pour un Secret | `worker.extraEnv` |
| Terraform | `api_env` | Modifiez `deploy/terraform/platform` |

## Secrets

| Variable | Utilisée par | Ce qu'elle protège |
| --- | --- | --- |
| `SLD_SECRET_VAULT` | api, schedule, worker, scanner | Les identifiants cloud et les connexions personnelles aux modèles. **Ne la changez jamais.** |
| `SLD_SECRET_KEY` | api, schedule, worker | Les sessions. Une nouvelle valeur déconnecte tout le monde. |
| `SLD_REMOTE_STATE_TOKEN` | api, schedule, remote-state | L'accès de l'API aux states |
| `SLD_STATE_TOKEN_KEY` | api, schedule, remote-state | Le token que reçoit chaque job, valable pour son propre state uniquement |
| `SLD_MCP_DELEGATION_KEY` | api, schedule, mcp | La preuve de la personne pour qui l'assistant lit |

La plateforme ne démarre pas avec un secret absent, trop court ou connu de tous.

## Atteindre des serveurs privés

La plateforme refuse de se connecter aux adresses privées, afin que personne ne puisse s'en servir pour explorer votre réseau. Listez celles que vous voulez :

| Variable | Exemple | Ouvre |
| --- | --- | --- |
| `SLD_KUBE_API_ALLOWLIST` | `10.0.0.5:6443` | Les serveurs d'API Kubernetes |
| `SLD_SSH_HOST_ALLOWLIST` | `10.0.1.20` | Les serveurs SSH |
| `SLD_VSPHERE_HOST_ALLOWLIST` | `vcenter.corp.local` | Les vCenters |
| `SLD_GIT_TRUSTED_HOSTS` | `git.corp.local` | Les serveurs Git en `git://` |

Définissez la même liste dans l'API et dans le worker.

## Où sont conservés les states Terraform

`SLD_STORAGE_BACKEND` dans remote-state :

| Valeur | À définir aussi |
| --- | --- |
| `local` | Rien : un volume dans `/data` |
| `s3` | `SLD_BUCKET`, `AWS_DEFAULT_REGION` et un rôle ou des clés |
| `gcp` | `SLD_BUCKET` et un service account |
| `azure` | `SLD_CONTAINER`, `AZURE_STORAGE_CONNECTION_STRING` |
| `mongodb` | `MONGODB_URL`, `MONGODB_USER`, `MONGODB_PASSWD` : pour les installations qui l'utilisent déjà |

Changer de backend ne déplace pas les states. Copiez-les d'abord, sinon le prochain plan voudra tout recréer.

## Limites

| Variable | Par défaut | Ce que c'est |
| --- | --- | --- |
| `SLD_DEPLOY_TMOUT` | `7200` | Secondes qu'un job peut durer |
| `SLD_GIT_TMOUT` | `60` | Secondes pour cloner un dépôt |
| `SLD_MCP_TOKEN_DAYS` | `90` | Durée de vie d'un token MCP personnel |
