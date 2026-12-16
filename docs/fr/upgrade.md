# Mise à niveau depuis la 3.x

La version 4 est une nouvelle plateforme avec la même idée. Lisez ceci avant de toucher à une installation en service.

## Stack Lifecycle Deployment devient Cloud Stack

Le projet s'appelait Stack Lifecycle Deployment, ou SLD, jusqu'à la version 3. Depuis la version 4, il s'appelle **Cloud Stack**. C'est le même projet, du même auteur.

Le dépôt garde son adresse, `Stack-Lifecycle-Deployment`, pour que les liens et les références déjà présents sur d'autres sites et projets continuent de fonctionner. Les images et les paramètres gardent aussi les préfixes `sld-` et `SLD_`. Ce qui change avec la version 4 est indiqué ci-dessous.

## Ce qui a disparu

| En 3.x | En 4.0 |
| --- | --- |
| MySQL | PostgreSQL uniquement |
| `sld-dashboard` (Flask) | `sld-web` (Next.js) |
| `sld-schedule` | Le service `schedule`, issu de l'image de l'API |
| API `/api/v1` | `/api/v2` uniquement |
| `sld_cli.py` | `deploy/compose/init.sh` et `sld-cli` |
| Manifestes Kustomize | Chart Helm |
| Squads | Projets, à l'intérieur d'un workspace |
| Images `latest` | Une version fixe, comme `4.0.0`. `latest` reste sur la 3.x pour qu'une ancienne installation ne passe pas seule à la 4.0. |
| Licence MIT | Apache License 2.0. Les versions jusqu'à la 3.6 restent sous MIT. |

## La voie sûre

Installez la 4.0 à côté de l'ancienne et déplacez les stacks une par une :

1. Installez la 4.0 avec sa propre base de données.
2. Ajoutez à nouveau les comptes et les stacks.
3. Pour chaque deployment, déplacez son state Terraform vers la nouvelle installation et lancez un plan. Il doit indiquer qu'il n'y a rien à changer.
4. Arrêtez l'ancienne installation quand tous les plans sont propres.

## Réutiliser l'ancienne base de données

L'API migre le schéma au démarrage : les squads deviennent des projets d'un premier workspace, et les rôles sont convertis vers les nouveaux. Elle a besoin de PostgreSQL ; depuis MySQL, copiez donc d'abord les données avec [pgloader](https://pgloader.io/), puis lancez ensuite [`postgres-post-migrate.sql`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/play-with-sld/migrations/postgres-post-migrate.sql).

> Travaillez sur une copie, et gardez l'ancien `SLD_SECRET_VAULT`. Cette voie a été utilisée entre des versions de développement. Elle n'a pas été testée à partir des versions 3.x.

La version 4 refuse de démarrer avec les clés de vault et de secret que d'anciens exemples ont publiées. Si la vôtre en fait partie, suivez la voie sûre.
