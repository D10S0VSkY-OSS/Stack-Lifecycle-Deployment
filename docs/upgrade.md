# Upgrade from 3.x

Version 4 is a new platform with the same idea. Read this before you touch an install that is in use.

## Stack Lifecycle Deployment is now Cloud Stack

The project was called Stack Lifecycle Deployment, or SLD, until version 3. From version 4 it is called **Cloud Stack**. It is the same project, by the same author.

The repository keeps its old address, `Stack-Lifecycle-Deployment`, so that the links and references other sites and projects already have keep working. The images and the settings also keep the `sld-` and `SLD_` prefixes. What did change with version 4 is listed below.

## What is gone

| In 3.x | In 4.0 |
| --- | --- |
| MySQL | PostgreSQL only |
| `sld-dashboard` (Flask) | `sld-web` (Next.js) |
| `sld-schedule` | The `schedule` service, from the API image |
| API `/api/v1` | `/api/v2` only |
| `sld_cli.py` | `deploy/compose/init.sh` and `sld-cli` |
| Kustomize manifests | Helm chart |
| Squads | Projects, inside a workspace |
| Images `latest` | A fixed version, such as `4.0.0`. `latest` stays on 3.x, so an old install does not jump to 4.0 by itself. |
| MIT license | Apache License 2.0. Releases up to 3.6 stay MIT. |

## The safe way

Install 4.0 next to the old one and move the stacks across one at a time:

1. Install 4.0 with its own database.
2. Add the accounts and the stacks again.
3. For each deployment, move its Terraform state to the new install and run a plan. It must say that there is nothing to change.
4. Stop the old install when every plan is clean.

## Reusing the old database

The API migrates the schema when it starts: squads become projects of a first workspace, and roles are mapped to the new ones. It needs PostgreSQL, so from MySQL copy the data with [pgloader](https://pgloader.io/) first and run [`postgres-post-migrate.sql`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/play-with-sld/migrations/postgres-post-migrate.sql) after it.

> Work on a copy, and keep the old `SLD_SECRET_VAULT`. This path has been used between development versions. It has not been tested from the 3.x releases.

Version 4 refuses to start with the vault and secret keys that old examples published. If yours is one of them, take the safe way.
