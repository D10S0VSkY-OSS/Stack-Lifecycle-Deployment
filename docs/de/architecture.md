# Architektur

Kleine Services rund um eine API, die die Regeln besitzt. Menschen erreichen das Portal; alles andere bleibt intern.

```text
 browser ──► web ──► api ──► postgres
                      │  └──► redis / rabbitmq ──► worker ──► your clouds
 your agents ► mcp ───┘                              │
                                                     ▼
                    schedule ──► queue         remote-state ──► disk or bucket
```

- **web** hält die Sitzung und ruft die API für den Browser auf.
- **api** entscheidet, wer was darf, und stellt die Jobs in die Queue.
- **worker** klont das Repository und führt die Engine aus: Terraform, OpenTofu, Terragrunt, Pulumi, CloudFormation, CDK, Ansible, Helm oder Kustomize.
- **remote-state** ist das HTTP-Backend von Terraform. Ein Job erreicht nur seinen eigenen State.
- **schedule** startet, was fällig ist.
- **mcp** gibt Agents schreibgeschützte Tools, mit den Berechtigungen der Person, die fragt.

Was jede Edition betreibt, steht unter [Editionen](editions.md).

## Innerhalb der API

Der Code ist nach Fachbereichen gegliedert: `deploy`, `stacks`, `workflows`, `tenancy`, `identity`, `cloud_accounts`, `clusters`, `budgets`, `scans` und weitere. Jeder hat dieselben drei Schichten:

| Schicht | Enthält | Darf importieren |
| --- | --- | --- |
| `domain` | Entities, Value Objects und die Regeln, die immer gelten müssen | Nichts von außen |
| `application` | Use Cases, die Daten, die sie aufnehmen und zurückgeben, und die Ports, die sie brauchen | `domain` |
| `infrastructure` | HTTP-Routen, SQL-Repositories, die Queue, Aufrufe anderer Systeme | Beide |

Ein Use Case verlangt, was er braucht, über einen Port, etwa ein Repository, und die Infrastruktur liefert den Adapter. `test_unit/test_architecture.py` schlägt fehl, wenn ein Import in die falsche Richtung zeigt.

Die State-Backends von remote-state funktionieren genauso: ein Port, `ObjectStore`, mit einem Adapter für Disk, S3, Cloud Storage, Blob Storage und MongoDB.

## Mitentwickeln

[`DEVELOP.md`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/DEVELOP.md) erklärt, wie du die Services aus dem Quellcode startest.
