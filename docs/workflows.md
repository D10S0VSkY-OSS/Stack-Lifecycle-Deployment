# Workflows

A workflow deploys several stacks in order, with approvals and conditions in between.

## Build one

In **Workflows**, create one and add steps. A step runs when the steps it needs have finished, and steps that do not depend on each other run at the same time.

| Step | What it does |
| --- | --- |
| Stack | Deploys a stack in a project and environment |
| Approval | Waits for a person |
| Condition | Compares an output of an earlier step and opens one branch |
| Join | Waits for several branches |
| Delay | Waits, up to seven days |
| Rollback | Destroys what an earlier step deployed |
| Trigger | Marks where the run starts |
| Notify | Sends a message to your integrations |

## Pass values between steps

A variable can take an output of an earlier step with `${step.outputs.name}`, for example the address of a server that Terraform created for the Ansible step that configures it. See [Ansible over SSH](ansible.md).

## When something fails

- The steps that needed it do not run, and the run is marked as failed.
- A step can be marked to run only on failure, such as a rollback or a message.
- A failed step can be retried without starting again.

## Keep the run moving

A run moves to its next step on its own, within about 15 seconds, or at once while its page is open. It goes on with the permissions of the person who started it: if they lose them, it stops there. After 7 days it only moves when somebody opens it.

Updating from 4.0.0: runs that were left waiting because nobody had the page open start moving again. Cancel the ones you no longer want before you update.

## From the API

| Call | Under `/api/v2/workspaces/{ws}` |
| --- | --- |
| Create or list | `POST`, `GET /workflows` |
| Start a run | `POST /workflows/{id}/runs` |
| Read a run and its steps | `GET /workflow-runs/{id}` |
| Move the run to its next step now | `POST /workflow-runs/{id}/advances` |
| Approve or reject a step | `POST /workflow-runs/{id}/nodes/{key}/approvals`, `/rejections` |
| Retry a step | `POST /workflow-runs/{id}/nodes/{key}/retries` |
| Cancel | `POST /workflow-runs/{id}/cancellation` |
