# AWS

ECS sur Fargate pour chaque service, avec RDS, ElastiCache et S3. Aucune machine à surveiller.

> Ces fichiers passent `terraform validate`. Le projet ne les a pas encore appliqués sur un compte réel : essayez-les d'abord dans un compte de test, et [ouvrez une issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) avec ce que vous constatez.

| Élément | Où il tourne |
| --- | --- |
| web | Service ECS derrière un Application Load Balancer avec votre certificat |
| api, worker, schedule, remote-state, mcp, scanner, opa | Services ECS dans des sous-réseaux privés, reliés par Service Connect |
| Base de données | RDS for PostgreSQL 16, chiffrée, sept jours de sauvegardes |
| File et cache | ElastiCache for Redis |
| States Terraform | Bucket S3 avec versions |
| Secrets | Secrets Manager |

Seul remote-state peut lire le bucket des states. Un deployment utilise le compte que son projet a dans **Fournisseurs**, jamais une identité de la plateforme.

## Installer

Il vous faut Terraform 1.5 ou une version ultérieure, des identifiants pour le compte et un certificat dans ACM pour l'adresse du portail, dans la même région.

```sh
cd deploy/terraform/aws
cat > terraform.tfvars <<'VARS'
region          = "eu-west-1"
public_url      = "https://cloudstack.example.com"
certificate_arn = "arn:aws:acm:eu-west-1:111122223333:certificate/..."
edition         = "light"        # ou "pro"
VARS
terraform init
terraform apply
terraform output load_balancer
```

Faites pointer le DNS de votre adresse vers l'output `load_balancer`.

`terraform.tfstate` contient les secrets générés, y compris la clé du vault. Conservez-le dans un [backend](https://developer.hashicorp.com/terraform/language/backend) privé et chiffré, et sauvegardez-le.

## Créer l'administrateur

Il vous faut le [plugin Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html) de l'AWS CLI.

```sh
task=$(aws ecs list-tasks --cluster cloudstack --service-name api --query 'taskArns[0]' --output text)
aws ecs execute-command --cluster cloudstack --task "$task" --container api \
  --interactive --command "python first_admin.py"
```

## Bon à savoir

- **Déployer une nouvelle version peut interrompre un job.** Fargate laisse deux minutes à un conteneur pour s'arrêter. Changez le worker quand rien ne tourne.
- **Les jobs s'exécutent à côté de la clé du vault**, dans le worker. Voir [security](security.md).
- **Coût** : le load balancer, la NAT gateway, la base de données, Redis et une task par service sont toujours actifs.
- Pour tout supprimer, définissez `deletion_protection = false`, faites un apply, videz le bucket et lancez `terraform destroy`. La clé du vault est aussi protégée : retirez d'abord son `prevent_destroy`.
