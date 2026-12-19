# 0001. The assistant proposes, the person executes

Date: 2026-12-17. Status: proposed.

## Context

"Create with Kiboop" turns a request in plain words into a Terraform stack, saves it in a
dedicated repository and deploys it. Nothing may be applied, destroyed or deleted without a
click, and every action must be recorded under the person, never under the assistant.

## Decision

- The assistant's credential stays read-only. It sends a composition (JSON), never Terraform.
  Saving, planning and applying answer 403 to it.
- The API checks the composition and renders the Terraform itself, always the same way. Text
  can never become an expression.
- The browser runs each step with the person's own session. It goes as far as the plan by
  itself only when every module is official. Applying always waits for a click.
- Official modules are pinned to an exact version. Modules from any other repository are
  copied into the stack, so what was reviewed is what runs.
- Each stack is pushed to its own branch, never forced, with the person as the author.

## Alternatives

- **Let the assistant write, with an approval prompt.** A prompt injection would hold a
  credential that can apply.
- **Let the model write the Terraform.** Flexible, but it cannot be checked before it runs.
- **One API job that runs everything.** It survives a closed tab, but needs a delegated write
  credential. Reconsider if people lose work by closing the page.

## Consequences

- Closing the page stops the flow at the current step. What is saved stays saved.
- The stack reads its `cloudstack/...` branch: do not delete it when merging.
- Applying computes the plan again, so the result can differ if the cloud changed meanwhile.
- The plan runs third-party modules on the worker. That is why they wait for a click.
