# Google Cloud

Cloud Run für jeden Service, mit Cloud SQL, Memorystore und einem Bucket. Es gibt keine Maschinen, um die du dich kümmern musst.

> Diese Dateien bestehen `terraform validate`. Das Projekt hat sie noch nicht in einem echten Account angewendet: Probiere sie zuerst in einem Testaccount aus und [öffne ein Issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) mit deinen Erkenntnissen.

| Teil | Wo er läuft |
| --- | --- |
| web | Cloud-Run-Service, offen zum Internet |
| api, remote-state, mcp, opa | Cloud-Run-Services, nur aus deinem Netzwerk erreichbar |
| worker, schedule, scanner | Cloud-Run-Worker-Pools: immer an, ohne Adresse |
| Datenbank | Cloud SQL for PostgreSQL 16, private Adresse, tägliche Backups |
| Queue und Cache | Memorystore for Redis, private Adresse |
| Terraform-States | Cloud-Storage-Bucket mit Versionierung |
| Secrets | Secret Manager |

Das Portal ist ein Next.js-Server, der die Sitzung hält und die API aufruft, also läuft es ebenfalls auf Cloud Run und nicht auf einem statischen Host. Die Worker lesen eine Queue und beantworten keine Anfragen, wofür Worker-Pools gedacht sind.

## Installation

Du brauchst ein Projekt mit Abrechnung, die `gcloud` CLI und Terraform 1.5 oder neuer.

```sh
gcloud auth application-default login
cd deploy/terraform/gcp
cat > terraform.tfvars <<'VARS'
project_id = "my-project"
region     = "europe-west1"
edition    = "light"        # oder "pro"
VARS
terraform init
terraform apply
terraform output url
```

`terraform.tfstate` enthält die erzeugten Secrets, auch den Vault-Key. Bewahre es in einem privaten, verschlüsselten [Backend](https://developer.hashicorp.com/terraform/language/backend) auf und sichere es.

## Den Administrator anlegen

Die API ist nicht im Internet erreichbar. Öffne eine Shell in ihrem Container:

```sh
gcloud beta run services ssh cloudstack-api --region europe-west1
python first_admin.py
```

## Deine eigene Domain

Setze `public_url = "https://cloudstack.example.com"`, wende an und ordne die Domain dem Service `cloudstack-web` zu, mit einem Load Balancer oder einem Cloud-Run-Domain-Mapping.

## Gut zu wissen

- **Das Deployen einer neuen Version kann einen Job abbrechen.** Cloud Run gibt einem Container 10 Sekunden zum Beenden. Wechsle den Worker, wenn nichts läuft.
- **Jobs laufen neben dem Vault-Key**, im Worker. Siehe [Sicherheit](security.md).
- **Kosten**: Die Datenbank, Redis, das NAT-Gateway und eine Instanz jedes Services sind immer an.
- Um alles zu löschen, setze `deletion_protection = false`, wende an, leere den Bucket und führe `terraform destroy` aus. Auch der Vault-Key ist geschützt: Entferne zuerst sein `prevent_destroy`.
