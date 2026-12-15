# AWS

ECS auf Fargate für jeden Service, mit RDS, ElastiCache und S3. Es gibt keine Maschinen, um die du dich kümmern musst.

> Diese Dateien bestehen `terraform validate`. Das Projekt hat sie noch nicht in einem echten Account angewendet: Probiere sie zuerst in einem Testaccount aus und [öffne ein Issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) mit deinen Erkenntnissen.

| Teil | Wo er läuft |
| --- | --- |
| web | ECS-Service hinter einem Application Load Balancer mit deinem Zertifikat |
| api, worker, schedule, remote-state, mcp, scanner, opa | ECS-Services in privaten Subnetzen, verbunden über Service Connect |
| Datenbank | RDS for PostgreSQL 16, verschlüsselt, sieben Tage Backups |
| Queue und Cache | ElastiCache for Redis |
| Terraform-States | S3-Bucket mit Versionierung |
| Secrets | Secrets Manager |

Nur remote-state kann den Bucket mit den States lesen. Ein Deployment nutzt das Konto, das sein Projekt unter **Anbieter** hat, nie eine Identität der Plattform.

## Installation

Du brauchst Terraform 1.5 oder neuer, Zugangsdaten für den Account und ein Zertifikat in ACM für die Adresse des Portals, in derselben Region.

```sh
cd deploy/terraform/aws
cat > terraform.tfvars <<'VARS'
region          = "eu-west-1"
public_url      = "https://cloudstack.example.com"
certificate_arn = "arn:aws:acm:eu-west-1:111122223333:certificate/..."
edition         = "light"        # oder "pro"
VARS
terraform init
terraform apply
terraform output load_balancer
```

Richte den DNS-Eintrag deiner Adresse auf den Output `load_balancer`.

`terraform.tfstate` enthält die erzeugten Secrets, auch den Vault-Key. Bewahre es in einem privaten, verschlüsselten [Backend](https://developer.hashicorp.com/terraform/language/backend) auf und sichere es.

## Den Administrator anlegen

Du brauchst das [Session-Manager-Plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html) der AWS CLI.

```sh
task=$(aws ecs list-tasks --cluster cloudstack --service-name api --query 'taskArns[0]' --output text)
aws ecs execute-command --cluster cloudstack --task "$task" --container api \
  --interactive --command "python first_admin.py"
```

## Gut zu wissen

- **Das Deployen einer neuen Version kann einen Job abbrechen.** Fargate gibt einem Container zwei Minuten zum Beenden. Wechsle den Worker, wenn nichts läuft.
- **Jobs laufen neben dem Vault-Key**, im Worker. Siehe [Sicherheit](security.md).
- **Kosten**: Der Load Balancer, das NAT-Gateway, die Datenbank, Redis und ein Task pro Service sind immer an.
- Um alles zu löschen, setze `deletion_protection = false`, wende an, leere den Bucket und führe `terraform destroy` aus. Auch der Vault-Key ist geschützt: Entferne zuerst sein `prevent_destroy`.
