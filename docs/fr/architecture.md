# Architecture

De petits services autour d'une API qui détient les règles. Les utilisateurs accèdent au portail ; tout le reste reste à l'intérieur.

```text
 browser ──► web ──► api ──► postgres
                      │  └──► redis / rabbitmq ──► worker ──► your clouds
 your agents ► mcp ───┘                              │
                                                     ▼
                    schedule ──► queue         remote-state ──► disk or bucket
```

- **web** garde la session et appelle l'API pour le navigateur.
- **api** décide qui peut faire quoi et met les jobs en file.
- **worker** clone le dépôt et exécute le moteur : Terraform, OpenTofu, Terragrunt, Pulumi, CloudFormation, CDK, Ansible, Helm ou Kustomize.
- **remote-state** est le backend HTTP de Terraform. Un job ne peut atteindre que son propre state.
- **schedule** lance ce qui arrive à échéance.
- **mcp** donne aux agents des outils en lecture seule, avec les permissions de la personne qui demande.

Ce que fait tourner chaque édition est décrit dans [editions](editions.md).

## À l'intérieur de l'API

Le code est organisé par domaine métier : `deploy`, `stacks`, `workflows`, `tenancy`, `identity`, `cloud_accounts`, `clusters`, `budgets`, `scans` et d'autres. Chacun a les trois mêmes couches :

| Couche | Contient | Peut importer |
| --- | --- | --- |
| `domain` | Entités, objets-valeurs et règles qui doivent toujours être respectées | Rien d'extérieur |
| `application` | Cas d'usage, les données qu'ils reçoivent et renvoient, et les ports dont ils ont besoin | `domain` |
| `infrastructure` | Routes HTTP, dépôts SQL, la file, appels à d'autres systèmes | Les deux |

Un cas d'usage demande ce dont il a besoin par un port, comme un dépôt, et l'infrastructure fournit l'adaptateur. `test_unit/test_architecture.py` échoue lorsqu'un import va dans le mauvais sens.

Les backends de state de remote-state fonctionnent de la même façon : un port, `ObjectStore`, avec un adaptateur pour le disque, S3, Cloud Storage, Blob Storage et MongoDB.

## Y contribuer

[`DEVELOP.md`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/DEVELOP.md) explique comment lancer les services depuis les sources.
