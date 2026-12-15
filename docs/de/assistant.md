# Assistent

Kiboop beantwortet Fragen zu deiner Infrastruktur und handelt, wenn du bestätigst. Er läuft mit einem Modell, das du mitbringst.

## Dein Modell verbinden

Öffne **Mein Konto → Dein Modell für Kiboop** und wähle eine Verbindung:

| Verbindung | Was du einfügst |
| --- | --- |
| Claude-Abo | Den Token, den `claude setup-token` ausgibt |
| ChatGPT-Abo (Codex) | Den Inhalt von `~/.codex/auth.json`, nach `codex login` |
| Anthropic-API-Key | Den Key |
| OpenAI-API-Key | Den Key |
| Anthropic-kompatibles Gateway | Seine Adresse und seinen Key |

Die Verbindung gehört dir: Sie beantwortet deine Fragen und niemandes sonst. Sie wird vor dem Speichern verschlüsselt und nie wieder angezeigt.

> Ein Abo ist persönlich. Nutze es nur für dich selbst und prüfe, ob die Bedingungen deines Anbieters diese Nutzung erlauben.

Melde dich für Codex eigens für Kiboop an. Die Sitzung wird innerhalb der Plattform erneuert, daher funktioniert die Kopie auf deinem Rechner nach einer Weile nicht mehr.

Ein falscher Key wird nicht beim Speichern erkannt, sondern erst bei der ersten Frage.

## Was er kann

- **Lesen**, was deine Rolle liest: Deployments, Stacks, Logs, Kosten und Findings.
- **Handeln**, wenn du bestätigst: Er bereitet einen Plan, ein Deployment oder einen Schedule vor, und du drückst den Button.
- **Erklären**, warum ein Lauf fehlgeschlagen ist, anhand seines Logs.

## Ein Gateway auf einer privaten Adresse

Die Plattform verbindet sich nur mit öffentlichen `https`-Adressen. Um ein Gateway in deinem eigenen Netzwerk zu nutzen, trage es in der API ein:

```sh
SLD_ASSISTANT_GATEWAY_ALLOWLIST=litellm:4000
```

## Stattdessen deinen eigenen Agent nutzen

Jeder MCP-Client kann die Plattform mit einem persönlichen Token lesen. Siehe [API und MCP](api.md#mcp).
