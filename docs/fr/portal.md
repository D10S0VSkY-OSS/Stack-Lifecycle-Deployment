# Autour du portail

À quoi sert chaque section, et qui peut l'utiliser.

| Section | Ce que vous y faites |
| --- | --- |
| Deployments | Plan, apply, destroy et vérification du drift. Chacun garde son log, son coût estimé et son historique. |
| Stacks | Enregistrer les dossiers Git qui peuvent être déployés, et choisir quels projets peuvent les utiliser. |
| [Workflows](workflows.md) | Déployer plusieurs stacks dans l'ordre, avec des approbations. |
| Planifications | Lancer un deployment, une vérification de drift, une politique ou un scan selon un calendrier. |
| Fournisseurs | Connecter des comptes cloud, des clusters et des serveurs. |
| [Kubernetes](clusters.md) | Voir et gérer ce qui tourne dans Kubernetes. |
| Intégrations | Conserver les tokens de GitHub, GitLab, Jira et d'autres. Les dépôts privés les utilisent. |
| Scans (Pro) | Vérifier le code de vos stacks et la posture de vos comptes cloud. |
| Gouvernance (Pro) | Repérer les ressources risquées ou gaspilleuses. Une politique qui détecte ne fait que lire ; une qui applique effectue des changements et demande un rôle qui l'autorise. |
| FinOps | Comparer les budgets aux dépenses et examiner les économies possibles. |

## Rôles

Un rôle s'applique là où vous le donnez : un workspace, un projet ou un environnement.

| Rôle | Peut |
| --- | --- |
| Propriétaire | Tout dans le workspace |
| Administrateur | Gérer les stacks, les deployments, les membres et les intégrations |
| Développement | Déployer et consulter |
| Compte de service | Déployer et consulter, pour les scripts et les clés d'API |
| FinOps | Gérer les budgets et les coûts, et consulter |
| Auditeur | Lecture seule |
| Lecteur | Lecture seule, là où il est attribué |

Vous pouvez créer vos propres rôles dans **Rôles**.

## Exporter en CSV

Le [client terminal](api.md#client-terminal) écrit dans un fichier les deployments, stacks, tasks, l'activité ou les utilisateurs, avec uniquement les lignes que vous avez le droit de voir :

```sh
SLD_TOKEN=... ./sld-cli export deployments deployments.csv
```
