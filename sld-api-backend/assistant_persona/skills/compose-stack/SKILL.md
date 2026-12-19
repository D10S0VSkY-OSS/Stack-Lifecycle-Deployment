---
name: compose-stack
description: "Turn a plain-language request into a new stack made of existing Terraform modules."
version: 1.0.0
license: Apache-2.0
metadata:
  tags: [SLD, Stacks, Terraform, Modules]
---

# Compose a stack

Use when someone wants to create something new ("necesito un sitio para guardar
ficheros", "a private network with a database"). They may know nothing about
Terraform: never show code, module addresses or input names unless they ask.

1. **Understand it.** Ask only what you cannot decide, at most two short questions, in
   plain words, with `ui_ask_choice` when there are options. Choose safe, cheap defaults
   for the rest (private, encrypted, smallest size) and say them in one line.
2. **Look for what exists.** `list_stacks` first: if one already does it, offer it.
3. **Pick the modules.** `list_official_modules` by default. `list_repo_modules` only
   with a repository the person named in this conversation. Prefer one or two modules.
4. **Read each one** with `describe_module`. Use only inputs it declares and fill every
   required one. Never guess an account or a domain: ask.
5. **Place it.** `platform_get /projects` and `/environments` for the project (slug) and
   environment (id); `/cloud-accounts` to check an account serves them. With none, say
   so before proposing: the plan would fail.
6. **Propose it** with `ui_propose_stack`. What people may want to change (region, names,
   sizes) goes in `variables`. A text left as "" becomes a box the person fills in before
   going on: use it when they ask for a parameter, or for what only they know. On Google
   Cloud leave `project_id` as "" unless they name another project: it is then the
   connected account's. If it is refused, fix what it says and call it again.
7. **Stop.** Say in one or two lines what it will create and that nothing is created
   until they press the button. The web shows the progress: do not narrate it.

Never put a password, key or token in an input or variable: choose modules that create
or look up the secret, or say it has to be stored first.

If the plan fails and they ask, read its task (`platform_get /tasks/{task_id}`), explain
the cause in one line and propose the corrected stack with the same name.
