# sld-cli

An interactive terminal UI for **kiboUp Cloudstack AI**, built with [Bubble Tea](https://github.com/charmbracelet/bubbletea).
It connects to the platform REST API and its assistant, lists resources with
**command autocomplete**, exports them to **CSV**, and lets you **ask the assistant**.

## Features

- 🎨 Pretty TUI (Bubble Tea + Lip Gloss) with a scrollable output pane.
- ⌨️ **Tab autocomplete** of commands.
- 📋 List resources (scoped to your role/squads by the API): `deployments`,
  `stacks`, `tasks`, `activity`, `users`.
- 📤 **CSV export**: `export <kind> <file.csv>` (also a non-interactive one-shot
  mode for scripts/cron).
- 🤖 **Ask the assistant**: `ask <question>` talks to the platform assistant (`/api/v2/workspaces/{ws}/assistant/agui`).

## Configuration (env)

| Var | Default | Meaning |
|-----|---------|---------|
| `SLD_API_URL` | `http://localhost:8000` | Platform API base URL |
| `SLD_TOKEN` | – | Bearer token / API key (skips login) |
| `SLD_USER` / `SLD_PASS` | – | Credentials for non-interactive login |

If no token/credentials are set, the CLI prompts for username/password.

## Build & run

With Go installed:

```bash
go build -o sld-cli .
./sld-cli
```

Without Go (using Docker):

```bash
docker run --rm -v "$PWD":/src -w /src golang:1.25 go build -o sld-cli .
./sld-cli
```

One-shot CSV export (no TUI):

```bash
SLD_TOKEN=... ./sld-cli export deployments deployments.csv
```

## Commands

```
deployments | stacks | tasks | activity | users   list resources
export <kind> <file.csv>                           write a list to CSV
ask <question>                                     ask the kiboUp Cloudstack AI assistant
clear | help | quit
```

Tab completes commands; ↑/↓ scroll the output; Ctrl+C quits.
