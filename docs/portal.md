# Around the portal

What each section is for, and who can use it.

| Section | What you do there |
| --- | --- |
| Deployments | Plan, apply, destroy and check drift. Each one keeps its log, estimated cost and history. |
| Stacks | Register the Git folders that can be deployed, and choose which projects may use them. |
| [Blueprints](blueprints.md) | Choose a ready-made piece, fill in its form and deploy it. |
| [Workflows](workflows.md) | Deploy several stacks in order, with approvals. |
| Schedules | Run a deployment, a drift check, a policy or a scan on a timetable. |
| Providers | Connect cloud accounts, clusters and servers. |
| [Clusters](clusters.md) | See and manage what runs in Kubernetes. |
| Integrations | Keep the tokens of GitHub, GitLab, Jira and others. Private repositories use them. |
| Scans (Pro) | Check the code of your stacks and the posture of your cloud accounts, once or every day. A finding with a known fix leads to its rule. |
| Governance (Pro) | Watch an account with ready-made rules, for security or for cost. They only report until you choose to fix, and deletions make you type the account's name. Fixing needs a role that allows it. |
| FinOps | Compare budgets with spend, and review savings. |

## Roles

A role applies where you give it: a workspace, a project or an environment.

| Role | Can |
| --- | --- |
| Owner | Everything in the workspace |
| Administrator | Manage stacks, deployments, members and integrations |
| Developer | Deploy and read |
| Service | Deploy and read, for scripts and API keys |
| FinOps | Manage budgets and costs, and read |
| Auditor | Read only |
| Viewer | Read only, where it is given |

You can create your own roles in **Roles**.

## Export to CSV

The [terminal client](api.md#terminal-client) writes deployments, stacks, tasks, activity or users to a file, with only the rows you may see:

```sh
SLD_TOKEN=... ./sld-cli export deployments deployments.csv
```
