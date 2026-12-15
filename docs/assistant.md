# Assistant

Kiboop answers questions about your infrastructure and acts when you confirm. It runs on a model that you bring.

## Connect your model

Open **My account → Your model for Kiboop** and choose one:

| Connection | What you paste |
| --- | --- |
| Claude subscription | The token that `claude setup-token` prints |
| ChatGPT subscription (Codex) | The content of `~/.codex/auth.json`, after `codex login` |
| Anthropic API key | The key |
| OpenAI API key | The key |
| Anthropic-compatible gateway | Its address and its key |

The connection is yours: it answers your questions and nobody else's. It is encrypted before it is stored and never shown again.

> A subscription is personal. Use it only for yourself, and check that the terms of your provider allow this use.

For Codex, sign in on purpose for Kiboop. The session is renewed inside the platform, so the copy on your computer stops working after a while.

A wrong key is not detected when you save it, but at the first question.

## What it can do

- **Read** what your role reads: deployments, stacks, logs, costs and findings.
- **Act** when you confirm: it prepares a plan, a deployment or a schedule, and you press the button.
- **Explain** why a run failed, from its log.

## A gateway on a private address

The platform only connects to public `https` addresses. To use a gateway in your own network, list it in the API:

```sh
SLD_ASSISTANT_GATEWAY_ALLOWLIST=litellm:4000
```

## Use your own agent instead

Any MCP client can read the platform with a personal token. See [API and MCP](api.md#mcp).
