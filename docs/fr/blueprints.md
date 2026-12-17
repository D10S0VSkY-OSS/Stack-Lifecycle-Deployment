# Blueprints

Un blueprint est un élément d’infrastructure prêt à déployer : quelqu’un le prépare une fois et le reste de l’équipe remplit un formulaire.

## En déployer un

1. Ouvrez **Stacks → Blueprints** et cherchez, ou ouvrez **Filtres** : origine, fournisseur et moteur.
2. Choisissez une carte et appuyez sur **Déployer**. Son formulaire s’ouvre.
3. Choisissez le projet et l’environnement, remplissez le formulaire et lancez un plan. Vérifiez-le, puis appliquez-le.

## Ce que vous voyez

| Origine | Ce qu’elle contient |
| --- | --- |
| Nouvelle application | Une application de départ : elle crée son dépôt, son infrastructure et son déploiement automatique |
| De votre équipe | Les stacks du workspace que vous pouvez voir |
| De la plateforme | Les blueprints fournis avec la plateforme. En choisir un l’ajoute à vos stacks, ouvert à tous les projets |
| Workflow | Des [workflows](workflows.md) dont les étapes sont déjà reliées |

Ceux de la plateforme demandent le droit d’ajouter des stacks et de déployer.

## Blueprints fournis avec la plateforme

| Blueprint | Ce qu’il crée |
| --- | --- |
| `aws_private_bucket` | Un bucket S3 privé, chiffré et avec versions |
| `aws_static_site` | Un bucket S3 privé derrière CloudFront, en HTTPS |
| `azure_storage` | Un compte de stockage avec un conteneur privé, fermé sauf aux adresses que vous indiquez |
| `gcp_web_service` | Un conteneur sur Cloud Run, privé sauf indication contraire |
| `k8s_web_app` | Un Deployment et un Service |

Ils créent des ressources dans votre compte, facturées par votre fournisseur. Leur code est dans [`blueprints/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/blueprints) : pour en modifier un, copiez le dossier dans un de vos dépôts et ajoutez-le comme stack. La plateforme doit pouvoir joindre github.com pour les lire.

## Créer une application

Quatre points de départ : un site Next.js, une API en Python, une API en Node et des pages statiques. Aujourd’hui, elles vont sur GitHub et Google Cloud Run.

1. Dans **Intégrations**, ajoutez un jeton GitHub. Un jeton classique demande les portées `repo` et `workflow` ; un jeton détaillé, l’écriture sur Administration, Contents et Workflows.
2. Choisissez l’application, appuyez sur **Créer l’application** et donnez-lui un nom. La plateforme crée un dépôt privé avec le code dans `app/` et le Terraform dans `infra/`, et ajoute `infra/` comme stack `gcp-<nom>`.
3. Déployez cette stack. Le service répond avec une page d’exemple.
4. Copiez la sortie `google_cloud` du déploiement. Dans GitHub, créez avec elle la **variable** Actions `GOOGLE_CLOUD`. Ce n’est pas un secret.
5. Lancez le workflow **Deploy**. Ensuite, chaque push dans `app/` déploie l’application.

GitHub entre dans Google avec sa propre identité, seulement depuis ce dépôt et sa branche principale : aucune clé n’est enregistrée. Le service est privé tant que vous n’activez pas `public`.

- Il faut le droit d’ajouter des stacks et de voir les intégrations.
- Le compte Google Cloud doit pouvoir activer des API et gérer Cloud Run, Artifact Registry, les comptes de service et les pools d’identités.
- Le jeton va aussi au worker à chaque déploiement qui clone un dépôt de ce serveur. Utilisez-en un réservé à la plateforme, limité à l’organisation où elle crée.
- En cas d’échec en cours de route, le dépôt n’est pas supprimé : le message donne son adresse et l’étape en cause.

## Publier les vôtres

Chaque stack est un blueprint. Placez chacune dans un dossier d’un dépôt Git, puis utilisez **Importer depuis Git** pour en enregistrer plusieurs à la fois. Pour qu’il soit facile à choisir et à remplir :

- Écrivez une description, choisissez une icône et des étiquettes : la recherche les lit.
- Sur la page du stack, organisez son formulaire : sections, libellés, aide, listes de valeurs et valeurs par défaut.
- Choisissez les projets qui peuvent l’utiliser.
