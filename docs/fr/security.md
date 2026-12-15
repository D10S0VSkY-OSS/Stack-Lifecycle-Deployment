# Sécurité et sauvegardes

Ce que la plateforme protège, ce qu'elle vous laisse, et les deux choses que vous ne devez jamais perdre.

## Sauvegardez ces deux éléments

1. **`SLD_SECRET_VAULT`.** Sans lui, les identifiants cloud stockés ne peuvent pas être lus, pas même à partir d'une sauvegarde de la base de données.
2. **Les states Terraform.** Ils font le lien entre la plateforme et ce qu'elle a déployé. Utilisez un bucket avec versions, ou copiez le volume.

Sauvegardez ensuite Postgres, comme n'importe quelle base de données.

## Qui peut lire les identifiants cloud

Les jobs s'exécutent dans le worker, qui détient la clé du vault. Terraform exécute le code de la stack : **toute personne qui peut déployer une stack qu'elle a écrite peut donc lire les identifiants que le worker peut ouvrir**. C'est acceptable pour une équipe qui fait confiance à ses membres, et inadapté à des inconnus.

Pour un isolement plus fort, le worker peut exécuter chaque job dans son propre conteneur, sans la clé du vault et avec un réseau filtré (`SLD_JOB_RUNNER=container`). Il lui faut l'accès à un daemon Docker. [`play-with-sld/docker`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/play-with-sld/docker) contient le proxy de sortie qui l'accompagne. Avec `SLD_SAAS_MODE=true`, la plateforme refuse d'exécuter des jobs dans le worker.

## Ce qui est déjà verrouillé

- Seul le portail est publié. L'API, la base de données et la file restent sur le réseau interne.
- Le navigateur ne détient jamais de token d'API : le portail le garde dans un cookie que les scripts ne peuvent pas lire.
- Les identifiants sont en écriture seule. L'API les stocke chiffrés et ne les renvoie jamais.
- Chaque job reçoit un token pour son propre state, qui expire.
- Les connexions vers des adresses privées sont refusées, sauf si vous [les listez](configuration.md#atteindre-des-serveurs-privés).
- Les conteneurs de la plateforme tournent sans root.

## Row-level security

Postgres peut aussi imposer la séparation entre les workspaces. Créez un second rôle qui ne possède pas les tables, utilisez-le comme utilisateur normal, et donnez l'adresse du propriétaire dans `SLD_DB_OWNER_URL`. L'API met en place les politiques au démarrage.

## Signaler une vulnérabilité

Utilisez le [signalement privé](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/security/advisories/new) de GitHub, pas une issue publique.
