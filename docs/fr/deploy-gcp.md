# Google Cloud

Cloud Run pour chaque service, avec Cloud SQL, Memorystore et un bucket. Aucune machine à surveiller.

> Ces fichiers passent `terraform validate`. Le projet ne les a pas encore appliqués sur un compte réel : essayez-les d'abord dans un compte de test, et [ouvrez une issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) avec ce que vous constatez.

| Élément | Où il tourne |
| --- | --- |
| web | Service Cloud Run, ouvert sur Internet |
| api, remote-state, mcp, opa | Services Cloud Run, accessibles uniquement depuis votre réseau |
| worker, schedule, scanner | Worker pools Cloud Run : toujours actifs, sans adresse |
| Base de données | Cloud SQL for PostgreSQL 16, adresse privée, sauvegardes quotidiennes |
| File et cache | Memorystore for Redis, adresse privée |
| States Terraform | Bucket Cloud Storage avec versions |
| Secrets | Secret Manager |

Le portail est un serveur Next.js qui garde la session et appelle l'API ; il tourne donc aussi sur Cloud Run et non sur un hébergement statique. Les workers lisent une file et ne répondent à aucune requête, ce pour quoi les worker pools existent.

## Installer

Il vous faut un projet avec facturation, la CLI `gcloud` et Terraform 1.5 ou une version ultérieure.

```sh
gcloud auth application-default login
cd deploy/terraform/gcp
cat > terraform.tfvars <<'VARS'
project_id = "my-project"
region     = "europe-west1"
edition    = "light"        # ou "pro"
VARS
terraform init
terraform apply
terraform output url
```

`terraform.tfstate` contient les secrets générés, y compris la clé du vault. Conservez-le dans un [backend](https://developer.hashicorp.com/terraform/language/backend) privé et chiffré, et sauvegardez-le.

## Créer l'administrateur

L'API n'est pas sur Internet. Ouvrez un shell dans son conteneur :

```sh
gcloud beta run services ssh cloudstack-api --region europe-west1
python first_admin.py
```

## Votre propre domaine

Définissez `public_url = "https://cloudstack.example.com"`, faites un apply, et associez le domaine au service `cloudstack-web` avec un load balancer ou un domain mapping Cloud Run.

## Bon à savoir

- **Déployer une nouvelle version peut interrompre un job.** Cloud Run laisse 10 secondes à un conteneur pour s'arrêter. Changez le worker quand rien ne tourne.
- **Les jobs s'exécutent à côté de la clé du vault**, dans le worker. Voir [security](security.md).
- **Coût** : la base de données, Redis, la NAT gateway et une instance de chaque service sont toujours actives.
- Pour tout supprimer, définissez `deletion_protection = false`, faites un apply, videz le bucket et lancez `terraform destroy`. La clé du vault est aussi protégée : retirez d'abord son `prevent_destroy`.
