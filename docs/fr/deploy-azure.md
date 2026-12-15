# Azure

Container Apps pour chaque service, avec PostgreSQL Flexible Server et Blob Storage. Aucune machine à surveiller.

> Ces fichiers passent `terraform validate`. Le projet ne les a pas encore appliqués sur un compte réel : essayez-les d'abord dans un compte de test, et [ouvrez une issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) avec ce que vous constatez.

| Élément | Où il tourne |
| --- | --- |
| web | Container App, ouverte sur Internet |
| api, worker, schedule, remote-state, mcp, scanner, opa | Container Apps, accessibles uniquement à l'intérieur de l'environnement |
| Base de données | PostgreSQL Flexible Server 16 dans son propre sous-réseau |
| File et cache | Redis dans une Container App |
| States Terraform | Conteneur Blob avec versions |
| Secrets | Secrets des Container Apps |

Le Redis géré d'Azure exige toujours un mot de passe et TLS, ce que la plateforme ne prend pas encore en charge. Redis tourne donc comme un conteneur de plus : s'il redémarre, les jobs qui attendaient dans la file doivent être relancés.

## Installer

Il vous faut un abonnement, la CLI `az` et Terraform 1.5 ou une version ultérieure.

```sh
az login
az provider register --namespace Microsoft.App
cd deploy/terraform/azure
cat > terraform.tfvars <<'VARS'
subscription_id = "00000000-0000-0000-0000-000000000000"
location        = "westeurope"
edition         = "light"        # ou "pro"
VARS
terraform init
terraform apply
terraform output url
```

`terraform.tfstate` contient les secrets générés, y compris la clé du vault. Conservez-le dans un [backend](https://developer.hashicorp.com/terraform/language/backend) privé et chiffré, et sauvegardez-le.

## Créer l'administrateur

```sh
az containerapp exec --resource-group cloudstack --name cloudstack-api \
  --command "python first_admin.py"
```

## Votre propre domaine

Définissez `public_url = "https://cloudstack.example.com"`, faites un apply, et ajoutez le domaine personnalisé à l'app `cloudstack-web`.

## Bon à savoir

- **Déployer une nouvelle version peut interrompre un job long.** Un conteneur dispose de dix minutes pour s'arrêter. Changez le worker quand rien ne tourne.
- **Les jobs s'exécutent à côté de la clé du vault**, dans le worker. Voir [security](security.md).
- **Coût** : la base de données et un réplica de chaque app sont toujours actifs.
- Pour tout supprimer, définissez `deletion_protection = false`, faites un apply et lancez `terraform destroy`. La clé du vault est aussi protégée : retirez d'abord son `prevent_destroy`.
