/** User guide ported from the legacy dashboard's Tech Docs page, with links to the web routes. */
export const DOCS_MARKDOWN = `
# Stack Lifecycle Deployment — User Guide

Everything you need to drive the platform: provision infrastructure as code, govern cost and
security, automate with workflows and schedules, and ask the SLD assistant.

## Getting started

Stack Lifecycle Deployment turns a Git repository of infrastructure as code into governed,
one-click deployments. The typical flow:

1. Register a cloud account (AWS/GCP/Azure/custom) with its credentials in [Providers](/providers).
2. Create a [stack](/stacks) pointing at your IaC Git repo and branch.
3. Launch a [deployment](/deploys) of that stack into an environment (plan → apply).
4. Watch logs, cost estimate and the automatic security scan on the deployment.
5. Govern continuously with [policies](/policies), [schedules](/schedules) and the assistant.

Admin-only sections (cloud accounts, users, configuration…) work for the owner and admin roles.

## Stacks

A stack is a reusable IaC template: a Git repo and branch, an IaC type (terraform, tofu,
terragrunt, pulumi, cloudformation, cdk, ansible, helm or kustomize), a tool version, optional engine options and the projects
allowed to use it.

1. Go to [Stacks](/stacks) and create a new one, or import several from a Git integration.
2. Set the Git repo, branch and IaC type. Private repos resolve their token from [Integrations](/integrations).
3. Pick which projects can deploy it.
4. Save — the stack now appears in the deploy form.

## Deployments

A deployment is one instance of a stack in an environment. From [Deployments](/deploys) you can
plan, apply, destroy, check drift, and see the live log, the estimated monthly cost and the
security posture.

### Per-deployment options

- IaC version override (blank = stack default).
- Lifecycle webhook URL — see Eventing below.
- Variables, tags and tfvars file.

The state is stored centrally (HTTP backend → remote-state service), so plans and applies are
consistent across runs.

## Eventing and webhooks

Deployments emit lifecycle events — \`started\` and \`succeeded\` / \`failed\` for
apply/destroy/plan/drift — to whatever sinks you configure.

### Per-deployment webhook

Add a lifecycle webhook URL on the deployment. The platform POSTs a JSON event there, signed with
\`X-SLD-Signature: sha256=…\` (HMAC) when a signing secret is set.

### Global sinks

In [Configuration](/settings) → Eventing: a global webhook, Apache Kafka, GCP Pub/Sub and AWS
EventBridge. Enable with \`SLD_EVENTING_ENABLED\`; validate with the test button. Webhook targets
are validated to block internal and metadata addresses.

\`\`\`json
{
  "event": "deployment.apply.succeeded",
  "action": "apply", "status": "succeeded",
  "deployment": { "id": 31, "name": "lambda", "squad": "blue",
                  "environment": "dev", "stack_name": "aws_lambda" },
  "task_id": "…", "timestamp": "…", "source": "sld"
}
\`\`\`

## Workflows

[Workflows](/workflows) chain deployments into a DAG: order steps, pass one stack's outputs into
another, and add human-in-the-loop gates. Run the whole graph and watch each node's status.
Definitions can be exported as YAML and imported from JSON.

## Schedules

[Schedules](/schedules) is one place for every recurring action — deployment
apply/destroy/plan/drift, governance and cost policies, and security scans — on a cron.

## Security scans and policies

- [Scans](/scans) — IaC static scans of your stacks and live cloud scans
  of accounts. IaC findings have no region/risk/remediation; those only apply to cloud scans.
- [Policies](/policies) — detect (and optionally enforce) risky resources: open security groups,
  public S3/RDS, unencrypted storage, IAM without MFA, stale access keys…

Detect is read-only; enforce acts and is role-gated.

## FinOps

- Overview — per-project budget vs estimated spend, over-budget flags.
- Cost policies — orphaned EBS/EIP, old snapshots, idle RDS, long-stopped EC2, gp2→gp3, untagged resources.

## SLD assistant

Connect your own model in **My account** first. The assistant answers in plain language, scoped to your role and projects. It can explain the
screen, navigate, pre-fill forms (never submits) and read platform and cloud data.

- Answer data questions (project-scoped).
- Render charts inline and add them to the dashboard.
- Admins: live read-only cloud data and cost recommendations.

Try: “how many deployments failed this week?”, “show a chart of stacks by type”.

## CSV exports

The main lists — deployments, stacks, users, tasks, activity logs — have an export button. The
export uses the same scoped API, so you only get the rows you are allowed to see.

## Command-line (sld-cli)

An interactive terminal UI with command autocomplete, resource tables, CSV export and agent chat.

\`\`\`bash
export SLD_API_URL=http://localhost:8000
./sld-cli                            # interactive TUI (Tab to autocomplete)
./sld-cli export deployments d.csv   # one-shot CSV
\`\`\`

## Settings and integrations

[Configuration](/settings) holds the platform settings, grouped in tabs — including LLM
providers, MCP, Eventing and Recommenders. Stored values override environment variables, and
credential secrets are encrypted at rest.

[Integrations](/integrations) stores provider tokens (GitHub/GitLab/Jira/…), encrypted and
project-scoped, used automatically when deployments need them.

## Users and roles

[Roles](/roles) map to capabilities. Built-in roles: owner (the whole platform), admin
(users, stacks, deployments and integrations of its projects), developer (deploy and read),
service (bots and API clients), viewer (read-only in its projects), auditor (read-only everywhere,
security scans) and finops (costs and budgets). Capabilities gate destructive actions (for
example policy enforce) and shape what each user sees.

Need the API reference? See the OpenAPI docs exposed by the API service.
`;
