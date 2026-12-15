# Éditions

Les deux éditions reposent sur le même code open source et les mêmes images. Light fait tourner moins de services ; Pro ajoute les scans de sécurité, les politiques et une file durable.

| | Light | Pro |
| --- | --- | --- |
| Deployments, workflows, planifications, drift | Oui | Oui |
| Workspaces, rôles, authentification unique (SSO) | Oui | Oui |
| Budgets et estimations de coût | Oui | Oui |
| Assistant, API et MCP | Oui | Oui |
| Clusters Kubernetes | Oui | Oui |
| Scans de posture des comptes cloud | Non | Oui |
| Scans d'IaC | Non | Oui |
| Politiques de gouvernance planifiées | Non | Oui |
| Politiques OPA pouvant bloquer un deployment | Non | Oui |
| File | Redis | RabbitMQ (Redis dans les clouds gérés) |
| Services | 8 | 11 |
| Mémoire au repos | Environ 1 Go | Environ 1,2 Go |

Un plan ou un apply demande plus de mémoire pendant son exécution : prévoyez 4 Go pour Light et 8 Go pour Pro.

## Ce qui tourne

| Service | Image | Light | Pro | Ce qu'il fait |
| --- | --- | --- | --- | --- |
| web | `sld-web` | Oui | Oui | Le portail. Le seul service auquel les utilisateurs accèdent. |
| api | `sld-api` | Oui | Oui | Règles, permissions et données. Migre la base de données au démarrage. |
| schedule | `sld-api` | Oui | Oui | Lance ce qui arrive à échéance. |
| worker | `sld-worker` | Oui | Oui | Exécute Terraform et les autres moteurs. |
| remote-state | `sld-remote-state` | Oui | Oui | States Terraform, avec verrous et historique. |
| mcp | `sld-mcp` | Oui | Oui | Outils en lecture seule pour l'assistant et vos propres agents. |
| postgres | `postgres` | Oui | Oui | La base de données. |
| redis | `redis` | Oui | Oui | Verrous, logs en direct et, en Light, la file. |
| scanner | `sld-scanner` | Non | Oui | Scans et politiques de gouvernance. |
| opa | `openpolicyagent/opa` | Non | Oui | Évalue vos politiques. |
| rabbitmq | `rabbitmq` | Non | Oui | La file, conservée sur disque. |

## Demander un scan à Light

L'API répond `503` avec le code `SCAN_WORKER_DISABLED`. Rien n'attend dans une file que personne ne lit.

## Changer d'édition

Les données restent en place dans les deux sens. Laissez d'abord se terminer les jobs en cours, car les deux éditions utilisent des files différentes.

- **Docker Compose** : définissez `COMPOSE_FILE=compose.yaml:compose.pro.yaml` dans `.env` et lancez `docker compose up -d`. Pour revenir en arrière, définissez-le à `compose.yaml` et ajoutez `--remove-orphans`.
- **Kubernetes** : `helm upgrade` avec ou sans `-f values-pro.yaml`.
- **Google Cloud, AWS, Azure** : changez `edition` et faites un apply.
