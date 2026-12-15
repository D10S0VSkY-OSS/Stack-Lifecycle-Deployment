# Architecture

Small services around one API that owns the rules. People reach the portal; everything else stays inside.

```text
 browser ──► web ──► api ──► postgres
                      │  └──► redis / rabbitmq ──► worker ──► your clouds
 your agents ► mcp ───┘                              │
                                                     ▼
                    schedule ──► queue         remote-state ──► disk or bucket
```

- **web** keeps the session and calls the API for the browser.
- **api** decides who may do what, and queues the jobs.
- **worker** clones the repository and runs the engine: Terraform, OpenTofu, Terragrunt, Pulumi, CloudFormation, CDK, Ansible, Helm or Kustomize.
- **remote-state** is the HTTP backend of Terraform. A job can only reach its own state.
- **schedule** starts what is due.
- **mcp** gives agents read-only tools, with the permissions of the person who asks.

What each edition runs is in [editions](editions.md).

## Inside the API

The code is organised by business area: `deploy`, `stacks`, `workflows`, `tenancy`, `identity`, `cloud_accounts`, `clusters`, `budgets`, `scans` and others. Each one has the same three layers:

| Layer | Holds | May import |
| --- | --- | --- |
| `domain` | Entities, value objects and the rules that must always hold | Nothing from outside |
| `application` | Use cases, the data they take and return, and the ports they need | `domain` |
| `infrastructure` | HTTP routes, SQL repositories, the queue, calls to other systems | Both |

A use case asks for what it needs through a port, such as a repository, and the infrastructure provides the adapter. `test_unit/test_architecture.py` fails when an import points the wrong way.

The state backends of remote-state work the same way: one port, `ObjectStore`, with an adapter for disk, S3, Cloud Storage, Blob Storage and MongoDB.

## Work on it

[`DEVELOP.md`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/DEVELOP.md) explains how to run the services from the source.
