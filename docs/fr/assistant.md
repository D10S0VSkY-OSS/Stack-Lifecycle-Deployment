# Assistant

Kiboop répond à vos questions sur votre infrastructure et agit lorsque vous confirmez. Il fonctionne avec un modèle que vous apportez.

## Connecter votre modèle

Ouvrez **Mon compte → Votre modèle pour Kiboop** et choisissez une option :

| Connexion | Ce que vous collez |
| --- | --- |
| Abonnement Claude | Le token qu'affiche `claude setup-token` |
| Abonnement ChatGPT (Codex) | Le contenu de `~/.codex/auth.json`, après `codex login` |
| API Anthropic | La clé |
| API OpenAI | La clé |
| LiteLLM ou autre passerelle | Son adresse et sa clé |

La connexion est la vôtre : elle répond à vos questions et à celles de personne d'autre. Elle est chiffrée avant d'être stockée et n'est plus jamais affichée.

> Un abonnement est personnel. Utilisez-le uniquement pour vous-même et vérifiez que les conditions de votre fournisseur autorisent cet usage.

Pour Codex, ouvrez une session dédiée à Kiboop. La session est renouvelée au sein de la plateforme ; la copie sur votre ordinateur cesse donc de fonctionner au bout d'un moment.

Une clé erronée n'est pas détectée à l'enregistrement, mais à la première question.

## Ce qu'il sait faire

- **Lire** ce que votre rôle lit : deployments, stacks, logs, coûts et constats.
- **Agir** lorsque vous confirmez : il prépare un plan, un deployment ou une planification, et vous appuyez sur le bouton.
- **Expliquer** pourquoi une exécution a échoué, à partir de son log.

## Une passerelle sur une adresse privée

La plateforme ne se connecte qu'à des adresses `https` publiques. Pour utiliser une passerelle de votre propre réseau, listez-la dans l'API :

```sh
SLD_ASSISTANT_GATEWAY_ALLOWLIST=litellm:4000
```

## Utiliser plutôt votre propre agent

Tout client MCP peut lire la plateforme avec un token personnel. Voir [API et MCP](api.md#mcp).
