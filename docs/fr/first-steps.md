# Premiers pas

D'une installation vide à un premier deployment, en cinq étapes.

## 1. Créer l'administrateur

Ouvrez le portail. Sur une installation neuve, il demande de créer l'administrateur, propriétaire de tout, puis un guide vous mène à votre premier déploiement en cinq étapes. La page se ferme définitivement dès qu'un utilisateur existe.

Sans navigateur, lancez-le dans le conteneur de l'API. Il demande le mot de passe et crée `admin`.

```sh
docker compose exec api python first_admin.py                              # Docker Compose
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py   # Kubernetes
```

Si l'installation n'est pas sur `localhost`, la page demande aussi un code, pour que personne ne la prenne avant vous. Demandez-le sur le serveur :

```sh
docker compose exec api python -m src.identity.infrastructure.setup_code
```

Sans accès au conteneur, calculez-le à partir du secret de l'installation :

```sh
printf first-administrator | openssl dgst -sha256 -hmac "$SLD_SECRET_KEY" -r | cut -c1-20
```

## 2. Nommez votre projet

Le guide vous le demande : un projet réunit vos deployments et possède des environnements, comme `dev` et `prod`. Vous pouvez ensuite connecter Git, c'est facultatif : un dépôt public n'a besoin de rien. Les sections suivantes reprennent les mêmes étapes, sans le guide.

## 3. Connecter un compte

Dans **Fournisseurs**, ajoutez un compte AWS, Google Cloud, Azure, Kubernetes, SSH ou vSphere et liez-le à un environnement. Ses secrets sont chiffrés avant d'être stockés, et l'API ne les renvoie jamais.

## 4. Ajouter une stack

Une stack est un dossier d'un dépôt Git. Dans **Stacks**, indiquez le dépôt, la branche, le dossier et le moteur. Le nom commence par le fournisseur : `aws_`, `gcp_`, `azure_`, `k8s_`, `vps_`, `vsphere_` ou `custom_`.

Un dossier Terraform a besoin d'un `variables.tf` : le formulaire de deployment en est généré.

## 5. Déployer

Dans **Deployments**, choisissez la stack, le projet et l'environnement, remplissez le formulaire et lancez un plan. Relisez-le, puis faites l'apply. Le log est en direct, et **Destroy** supprime ce qui a été créé.

Il existe des stacks d'exemple pour chaque moteur dans [`examples/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/examples/localstack).
