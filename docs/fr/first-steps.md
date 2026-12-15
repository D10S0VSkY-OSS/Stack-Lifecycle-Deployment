# Premiers pas

D'une installation vide à un premier deployment, en cinq étapes.

## 1. Créer l'administrateur

Lancez-le dans le conteneur de l'API. Il demande le mot de passe, et la plateforme le refuse dès qu'un administrateur existe.

```sh
docker compose exec api python first_admin.py                              # Docker Compose
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py   # Kubernetes
```

Connectez-vous en tant que `admin`.

## 2. Créer un workspace

Le portail le demande la première fois. Un workspace contient des projets, et chaque projet a des environnements, tels que `dev` et `prod`.

## 3. Connecter un compte

Dans **Fournisseurs**, ajoutez un compte AWS, Google Cloud, Azure, Kubernetes, SSH ou vSphere et liez-le à un environnement. Ses secrets sont chiffrés avant d'être stockés, et l'API ne les renvoie jamais.

## 4. Ajouter une stack

Une stack est un dossier d'un dépôt Git. Dans **Stacks**, indiquez le dépôt, la branche, le dossier et le moteur. Le nom commence par le fournisseur : `aws_`, `gcp_`, `azure_`, `k8s_`, `vps_`, `vsphere_` ou `custom_`.

Un dossier Terraform a besoin d'un `variables.tf` : le formulaire de deployment en est généré.

## 5. Déployer

Dans **Deployments**, choisissez la stack, le projet et l'environnement, remplissez le formulaire et lancez un plan. Relisez-le, puis faites l'apply. Le log est en direct, et **Destroy** supprime ce qui a été créé.

Il existe des stacks d'exemple pour chaque moteur dans [`examples/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/examples/localstack).
