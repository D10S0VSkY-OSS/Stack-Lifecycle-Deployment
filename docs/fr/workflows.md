# Workflows

Un workflow déploie plusieurs stacks dans l'ordre, avec des approbations et des conditions entre elles.

## En construire un

Dans **Workflows**, créez-en un et ajoutez des étapes. Une étape s'exécute lorsque les étapes dont elle dépend sont terminées, et les étapes indépendantes les unes des autres s'exécutent en même temps.

| Étape | Ce qu'elle fait |
| --- | --- |
| Stack | Déploie une stack dans un projet et un environnement |
| Approbation | Attend une personne |
| Condition | Compare un output d'une étape précédente et ouvre une branche |
| Joindre des branches | Attend plusieurs branches |
| Attente | Attend, jusqu'à sept jours |
| Rollback | Détruit ce qu'une étape précédente a déployé |
| Déclenchement manuel | Marque l'endroit où l'exécution démarre |
| Notification | Envoie un message à vos intégrations |

## Passer des valeurs d'une étape à l'autre

Une variable peut prendre un output d'une étape précédente avec `${step.outputs.name}`, par exemple l'adresse d'un serveur créé par Terraform pour l'étape Ansible qui le configure. Voir [Ansible via SSH](ansible.md).

## Quand quelque chose échoue

- Les étapes qui en dépendaient ne s'exécutent pas, et l'exécution est marquée comme échouée.
- Une étape peut être marquée pour ne s'exécuter qu'en cas d'échec, comme un rollback ou un message.
- Une étape échouée peut être relancée sans tout recommencer.

## Garder l'exécution en mouvement

Une exécution passe à son étape suivante lorsque quelque chose le lui demande. La page **Workflows** le fait tant qu'elle est ouverte. Si personne n'a la page ouverte, l'étape en cours se termine et la suivante attend, délais compris, jusqu'à ce que quelqu'un l'ouvre ou qu'un script appelle `advances`.

## Depuis l'API

| Appel | Sous `/api/v2/workspaces/{ws}` |
| --- | --- |
| Créer ou lister | `POST`, `GET /workflows` |
| Lancer une exécution | `POST /workflows/{id}/runs` |
| Lire une exécution et ses étapes | `GET /workflow-runs/{id}` |
| Faire passer l'exécution à son étape suivante ; à appeler toutes les quelques secondes | `POST /workflow-runs/{id}/advances` |
| Approuver ou rejeter une étape | `POST /workflow-runs/{id}/nodes/{key}/approvals`, `/rejections` |
| Relancer une étape | `POST /workflow-runs/{id}/nodes/{key}/retries` |
| Annuler | `POST /workflow-runs/{id}/cancellation` |
