# Konfiguration

Alles ist eine Umgebungsvariable. Die Installer setzen, was nötig ist; der Rest ist optional.

## Wo du sie setzt

| Installation | API und Scheduler | Worker |
| --- | --- | --- |
| Docker Compose | `environment` von `api` und `schedule` in `compose.override.yaml` | `environment` von `worker` |
| Kubernetes | `api.extraEnv`, oder `api.extraEnvFrom` für ein Secret | `worker.extraEnv` |
| Terraform | `api_env` | `deploy/terraform/platform` bearbeiten |

## Secrets

| Variable | Verwendet von | Was sie schützt |
| --- | --- | --- |
| `SLD_SECRET_VAULT` | api, schedule, worker, scanner | Cloud-Zugangsdaten und persönliche Modellverbindungen. **Niemals ändern.** |
| `SLD_SECRET_KEY` | api, schedule, worker | Sitzungen. Ein neuer Wert meldet alle ab. |
| `SLD_REMOTE_STATE_TOKEN` | api, schedule, remote-state | Den Zugriff der API auf die States |
| `SLD_STATE_TOKEN_KEY` | api, schedule, remote-state | Den Token, den jeder Job erhält, gültig nur für seinen eigenen State |
| `SLD_MCP_DELEGATION_KEY` | api, schedule, mcp | Den Nachweis, für wen der Assistent liest |

Die Plattform startet nicht, wenn ein Secret fehlt, zu kurz oder allgemein bekannt ist.

## Auf private Server zugreifen

Die Plattform verweigert Verbindungen zu privaten Adressen, damit niemand sie nutzen kann, um dein Netzwerk auszukundschaften. Liste die gewünschten auf:

| Variable | Beispiel | Öffnet |
| --- | --- | --- |
| `SLD_KUBE_API_ALLOWLIST` | `10.0.0.5:6443` | Kubernetes-API-Server |
| `SLD_SSH_HOST_ALLOWLIST` | `10.0.1.20` | SSH-Server |
| `SLD_VSPHERE_HOST_ALLOWLIST` | `vcenter.corp.local` | vCenter |
| `SLD_GIT_TRUSTED_HOSTS` | `git.corp.local` | Git-Server über `git://` |

Setze dieselbe Liste in der API und im Worker.

## Wo die Terraform-States liegen

`SLD_STORAGE_BACKEND` in remote-state:

| Wert | Zusätzlich setzen |
| --- | --- |
| `local` | Nichts: ein Volume in `/data` |
| `s3` | `SLD_BUCKET`, `AWS_DEFAULT_REGION` und eine Rolle oder Keys |
| `gcp` | `SLD_BUCKET` und ein Service Account |
| `azure` | `SLD_CONTAINER`, `AZURE_STORAGE_CONNECTION_STRING` |
| `mongodb` | `MONGODB_URL`, `MONGODB_USER`, `MONGODB_PASSWD`: für Installationen, die es schon nutzen |

Ein Wechsel des Backends verschiebt die States nicht. Kopiere sie zuerst, sonst will der nächste Plan alles neu erstellen.

## Kosten der Pläne

Standardmäßig stammen die Kosten eines Plans aus einer kleinen internen Tabelle. Für echte Listenpreise von AWS, Azure und Google Cloud setzen Sie dies in der API oder in den Einstellungen:

| Variable | Wert |
| --- | --- |
| `SLD_COST_ESTIMATOR` | `price-api` |
| `SLD_PRICE_API_URL` | Die Adresse einer mit Infracost kompatiblen Preis-API: `https://…` oder ein Dienstname in einem internen Netz |
| `SLD_PRICE_API_KEY` | Ihr Schlüssel |

Der Worker liest den Plan selbst und fragt nur Preise ab, der Plan bleibt also auf Ihren Servern. Fällt die Preis-API aus, wird die interne Tabelle verwendet. Unterstützt werden Pläne von Terraform, OpenTofu und Terragrunt; mit `SLD_JOB_RUNNER=container` wird die interne Tabelle verwendet.

## Limits

| Variable | Standard | Was sie ist |
| --- | --- | --- |
| `SLD_DEPLOY_TMOUT` | `7200` | Sekunden, die ein Job dauern darf |
| `SLD_GIT_TMOUT` | `60` | Sekunden zum Klonen eines Repositorys |
| `SLD_MCP_TOKEN_DAYS` | `90` | Lebensdauer eines persönlichen MCP-Tokens |
