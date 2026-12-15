# Azure

Container Apps für jeden Service, mit PostgreSQL Flexible Server und Blob Storage. Es gibt keine Maschinen, um die du dich kümmern musst.

> Diese Dateien bestehen `terraform validate`. Das Projekt hat sie noch nicht in einem echten Account angewendet: Probiere sie zuerst in einem Testaccount aus und [öffne ein Issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) mit deinen Erkenntnissen.

| Teil | Wo er läuft |
| --- | --- |
| web | Container App, offen zum Internet |
| api, worker, schedule, remote-state, mcp, scanner, opa | Container Apps, nur innerhalb der Umgebung erreichbar |
| Datenbank | PostgreSQL Flexible Server 16 in einem eigenen Subnetz |
| Queue und Cache | Redis in einer Container App |
| Terraform-States | Blob-Container mit Versionierung |
| Secrets | Container-Apps-Secrets |

Azures verwaltetes Redis verlangt immer ein Passwort und TLS, was die Plattform noch nicht unterstützt. Stattdessen läuft Redis als ein weiterer Container: Wenn er neu startet, müssen die Jobs, die in der Queue warteten, erneut gestartet werden.

## Installation

Du brauchst ein Abonnement, die `az` CLI und Terraform 1.5 oder neuer.

```sh
az login
az provider register --namespace Microsoft.App
cd deploy/terraform/azure
cat > terraform.tfvars <<'VARS'
subscription_id = "00000000-0000-0000-0000-000000000000"
location        = "westeurope"
edition         = "light"        # oder "pro"
VARS
terraform init
terraform apply
terraform output url
```

`terraform.tfstate` enthält die erzeugten Secrets, auch den Vault-Key. Bewahre es in einem privaten, verschlüsselten [Backend](https://developer.hashicorp.com/terraform/language/backend) auf und sichere es.

## Den Administrator anlegen

```sh
az containerapp exec --resource-group cloudstack --name cloudstack-api \
  --command "python first_admin.py"
```

## Deine eigene Domain

Setze `public_url = "https://cloudstack.example.com"`, wende an und füge der App `cloudstack-web` die benutzerdefinierte Domain hinzu.

## Gut zu wissen

- **Das Deployen einer neuen Version kann einen langen Job abbrechen.** Ein Container hat zehn Minuten zum Beenden. Wechsle den Worker, wenn nichts läuft.
- **Jobs laufen neben dem Vault-Key**, im Worker. Siehe [Sicherheit](security.md).
- **Kosten**: Die Datenbank und ein Replikat jeder App sind immer an.
- Um alles zu löschen, setze `deletion_protection = false`, wende an und führe `terraform destroy` aus. Auch der Vault-Key ist geschützt: Entferne zuerst sein `prevent_destroy`.
