# API ⇄ Worker contract

The worker is decoupled from the API: the API does **not** import worker code.
It enqueues Celery tasks **by name** and serializes the payload as a plain dict.
This file is the contract. If you change a task name or payload shape here, you
must update the API side too: `sld-api-backend/src/shared/contracts/tasks.py`.

## Transport
- Broker: Celery (RabbitMQ via `amqp` in dev, Redis supported). Configured in
  `config/celery_config.py` from `BROKER_*` env vars.
- Result backend: `db+postgresql+psycopg` (so the API can read task results / `.get()`).
- Worker entrypoint: `celery --app src.worker.tasks.terraform_worker worker -Q <queues>`.

## Tasks (name → payload → queue)

| Task name          | args                              | queue        | returns |
|--------------------|-----------------------------------|--------------|---------|
| `pipeline Deploy`  | `[DeployParams.model_dump()]`     | `any`/squad  | apply result dict |
| `pipeline Destroy` | `[DeployParams.model_dump()]`     | `any`/squad  | destroy result dict |
| `pipeline Plan`    | `[DeployParams.model_dump()]`     | `any`/squad  | plan result dict (carries `cost` when available) |
| `pipeline Drift`   | `[DeployParams.model_dump()]`     | `any`/squad  | drift result dict (`drift: bool`; rc 2 = drift, not an error) |
| `pipeline Import`  | `[DeployParams.model_dump()]` (with `import_blocks`) | `any`/squad | import result dict (`generated_config`, optional `reconcile`); NO apply |
| `pipeline PowerOff`| `[DeployParams.model_dump()]`     | `any`/squad  | `power`: status, per-resource result, `saved` capacities; never retried |
| `pipeline PowerOn` | `[DeployParams.model_dump()]` (with `power_restore`) | `any`/squad | `power`: status and per-resource result; never retried |
| `pipeline git pull`| `[DownloadGitRepoParams.model_dump()]` | `squad` | vars/tfvars dict (API `.get()`s it) |

Queue selection for deploy/destroy/plan: `any` unless `SLD_TASK_ROUTE=true`,
then the squad name (workers run one queue per squad).

## Payload shapes (duplicated on both sides)

`DeployParams`: git_repo, name, stack_name, environment, squad, branch,
iac_type, version, variables (dict), secreto (encrypted creds), variables_file,
project_path, user, task_id, git_token, import_blocks (list of {address, id};
used only by `pipeline Import`), engine_options (dict, default `{}`),
power_restore (dict by resource address, default `{}`; used only by `pipeline PowerOn`),
cost_estimator (`{url, workspace_id, api_key}` with the key vault-encrypted, default `{}`:
plans are priced by Coin instead of the built-in price book; any Coin failure keeps the
built-in estimate with `fallback_reason`).

Power jobs call AWS with boto3 from the job's own credentials. A custom endpoint
(`AWS_ENDPOINT_URL` in the account's extra variables, e.g. LocalStack) is used only
when its exact `host:port` is in the operator's `SLD_POWER_ENDPOINT_ALLOWLIST`
(comma-separated, empty by default); otherwise each resource fails with
`ENDPOINT_NOT_ALLOWED`. The job container does not receive that variable, so under
the container runner only real AWS endpoints (through the egress proxy) are reached.
Results carry error codes only, never an error's text.

`DownloadGitRepoParams`: git_repo, name, stack_name, environment, squad,
branch, project_path, git_token, iac_type (default `terraform`),
engine_options (default `{}`). The worker validates engine_options here, so a
stack with unusable options is rejected when it is saved.

Both new fields have defaults: a payload without them is a terraform deploy,
exactly as before.

## IaC engines (`iac_type` → engine)

One adapter per engine behind the port in
`src/worker/domain/interfaces/engine.py`; the dispatch table is
`src/worker/providers/engines/__init__.py`. An unknown `iac_type` fails the
task instead of silently running terraform.

| iac_type         | tool (version = stack `tf_version`)  | actions                              | state / outputs |
|------------------|--------------------------------------|--------------------------------------|-----------------|
| `terraform`      | terraform, downloaded per version    | plan apply destroy drift import      | SLD remote state |
| `tofu`           | OpenTofu, downloaded per version     | plan apply destroy drift import      | SLD remote state |
| `terragrunt`     | terragrunt + terraform/tofu          | plan apply destroy drift import      | SLD remote state for single units without their own backend |
| `pulumi`         | pulumi, downloaded per version       | plan apply destroy                   | `backend_url`; outputs published to SLD |
| `cloudformation` | boto3 change sets (version ignored)  | plan apply destroy                   | CloudFormation; outputs published to SLD |
| `cdk`            | `npx aws-cdk@<version>`              | plan apply destroy                   | CloudFormation; outputs published to SLD |
| `ansible`        | the image's ansible-core (version ignored) | plan (check mode) apply        | none; outputs from `$SLD_OUTPUTS_FILE` |
| `helm`           | the image's helm (version ignored)         | plan (server dry run) apply destroy | the release in the cluster; outputs `release`, `namespace` |
| `kustomize`      | the image's kubectl (version ignored)      | plan (server dry run) apply destroy | the cluster; no outputs |

Tools run with an allowlisted environment (`src/worker/application/tool_env.py`):
PATH, HOME, locale, proxy, CA and tool-cache variables from the worker, plus
the job's credentials and the engine's variables. No other worker variable
reaches them; AWS stacks without static keys keep the pod's web identity.

An action the engine does not support returns rc 1 with a message. Outputs
are published to `terraform_state/<state_key>` in the terraform shape (`{"outputs": {k: {"value": v}}}`), so `/deploy/output` works
for every engine. `state_key` comes in the payload (`deployments.state_key`:
`ws-<workspace>--<random>` for new deployments, the old
`<stack>-<squad>-<env>-<name>` for migrated ones); a payload without it falls
back to the old formula.

### engine_options

- terraform, tofu: only `provider_versions`, `{"namespace/type": "X.Y.Z"}` (an
  optional registry host prefix is allowed). Exact versions, written as
  `sld_provider_versions_override.tf`, so they replace the repository's own
  constraint. For repositories SLD cannot change that leave a provider unpinned.
- terragrunt:
  - `tf_binary`: `terraform` | `tofu` (default `terraform`)
  - `tf_version`: default `SLD_TERRAGRUNT_TF_VERSION` or `1.6.5`
  - `flags`: `{name: true | value | [values]}`, any `terragrunt run` flag
    (`src/worker/providers/engines/terragrunt_flags.py`). SLD sets the
    terraform path and non-interactive mode itself, so `tf-path`,
    `non-interactive` and `no-color` are rejected.
  - `tf_args`: extra terraform args, e.g. `["-target=module.vpc"]`
  - `sld_backend`: force SLD's http backend on or off. The default is on for
    single units whose terragrunt.hcl declares no `remote_state`/`generate`.

  Without `flags` the worker runs the plain `terragrunt <command>` shortcuts
  it always ran, so any terragrunt version works. With `flags` it runs
  `terragrunt run <flags> -- <command>`, which needs terragrunt v0.74 or
  newer; `flags.all = true` runs the whole stack with plans saved under
  `--out-dir` (destroy, drift and import never use saved plans). Variables
  reach terragrunt as `TF_VAR_*`.
- pulumi: `backend_url` (required, persistent: s3://, gs://, azblob://,
  https://api.pulumi.com; `file://` is rejected), `stack`,
  `secrets_provider`, `refresh`. Variables become stack config
  (`<project>:<key>` unless the key has a namespace).
- cloudformation: `template_file` (default `template.yaml`, inside the
  stack), `stack_name`, `capabilities`, `tags`, `role_arn`. Variables become
  template parameters.
- cdk: `stacks` (default `--all`), `toolkit_stack_name`, `exclusively`.
  Variables become CDK context.
- ansible: `playbook` (default `site.yml`), `inventory` (a file inside the
  stack; default: SLD's own, below), `limit`, `tags`.
  - Variables become extra vars, every string tagged `!unsafe`: a value is
    data, never a template (`{{ lookup('pipe', ...) }}` stays text). A
    variable named `ansible_*` is refused: extra vars beat the inventory, so it
    could move the play to the worker or past the pinned host key.
  - SLD's inventory: for an ssh (VPS) account, one host, `server`, reached with
    the account's key and pinned host key; otherwise no hosts (plays use the
    implicit `localhost`). The image ships ansible-core only: no cloud SDK
    (boto3, google-auth, azure) for its Python, so cloud modules do not run
    yet, even with their collection in `requirements.yml`. SSH
    options come from the environment, so a repository's ansible.cfg cannot
    turn host key checking off.
  - `plan` is `--check --diff`: tasks marked `check_mode: false` still run.
    No destroy (a teardown is a playbook with `state: absent`) and no drift
    (check mode exits 0 with changes).
  - A `requirements.yml` in the stack is installed first (`ansible-galaxy
    install -r`), into the run dir. The container runner needs
    `galaxy.ansible.com` in its egress allowlist.
  - Outputs: the playbook writes one JSON object to `$SLD_OUTPUTS_FILE` on the
    worker (`delegate_to: localhost`).
- helm and kustomize run against the cluster of a `kubernetes` account (stack
  name prefix `k8s_`). SLD writes the kubeconfig itself from the account's
  server, CA and token: the server address is resolved once and must be public
  unless listed in `SLD_KUBE_API_ALLOWLIST`, `tls-server-name` keeps the
  certificate checked against the host, and no exec or auth plugin can appear.
  Account variables named `KUBE*` or `HELM_*` are dropped.
- helm: `chart` (default `.`), `release` (default: the deployment's name),
  `namespace` (default `default`), `values_files`, `create_namespace`,
  `repository` and `version`. With `repository` (https, no credentials, a public
  host) `chart` is the chart's name in it and helm fetches it (`--repo`). Only with
  the container runner (`SLD_JOB_RUNNER=container`): helm follows the URLs in the
  repository's index.yaml, and only the egress proxy checks every connection;
  that host goes in its allowlist. Every release carries
  the label `sld-deployment=<release>`, which the Kubernetes view links back.
  Variables become one values file, applied after `values_files`. `plan` is
  `upgrade --install --dry-run=server`, `apply` adds `--wait`, `destroy` is
  `uninstall --ignore-not-found` (a release already gone is not an error).
  A `Chart.lock` makes it run `helm dependency build` first (the
  container runner needs the chart repositories in its egress allowlist).
  Plugins stay off (`HELM_PLUGINS` points at an empty dir) and no
  post-renderer is ever passed. No drift.
- kustomize: `path` (default `.`). `kubectl apply -k` server-side as field
  manager `sld`; a conflict fails, it is never forced. `plan` is
  `--dry-run=server`, `destroy` is `delete -k`. No variables (refused), no exec
  plugins or helm generator (their flags are never passed). No drift.

The authoritative worker-side models live in
`src/worker/domain/entities/worker.py`.
