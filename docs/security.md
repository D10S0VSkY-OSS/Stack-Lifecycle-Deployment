# Security and backups

What the platform protects, what it leaves to you, and the two things you must never lose.

## Back up these two

1. **`SLD_SECRET_VAULT`.** Without it, the stored cloud credentials cannot be read, not even from a backup of the database.
2. **The Terraform states.** They are the link between the platform and what it deployed. Use a bucket with versions, or copy the volume.

Then back up Postgres, as you would any database.

## Who can read the cloud credentials

Jobs run inside the worker, which holds the vault key. Terraform runs the code of the stack, so **anyone who may deploy a stack that they wrote can read the credentials the worker can open**. This is right for a team that trusts its members, and wrong for strangers.

For stronger isolation, the worker can run each job in its own container, without the vault key and with a filtered network (`SLD_JOB_RUNNER=container`). It needs access to a Docker daemon. [`play-with-sld/docker`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/play-with-sld/docker) has the egress proxy that goes with it. With `SLD_SAAS_MODE=true`, the platform refuses to run jobs inside the worker.

## What is already closed

- Only the portal is published. The API, the database and the queue stay on the internal network.
- The browser never holds an API token: the portal keeps it in a cookie that scripts cannot read.
- Credentials are write-only. The API stores them encrypted and never returns them.
- Each job gets a token for its own state, which expires.
- Connections to private addresses are refused unless you [list them](configuration.md#reach-private-servers).
- The platform's containers run without root.

## Row-level security

Postgres can enforce the separation between workspaces as well. Create a second role that does not own the tables, use it as the normal user, and give the owner's address in `SLD_DB_OWNER_URL`. The API sets up the policies when it starts.

## Report a vulnerability

Use [private reporting](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/security/advisories/new) on GitHub, not a public issue.
