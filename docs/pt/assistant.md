# Assistente

O Kiboop responde perguntas sobre a sua infraestrutura e age quando você confirma. Ele roda em um modelo que você traz.

## Conecte seu modelo

Abra **A minha conta → O teu modelo para o Kiboop** e escolha um:

| Conexão | O que você cola |
| --- | --- |
| Assinatura do Claude | O token que o `claude setup-token` imprime |
| Assinatura do ChatGPT (Codex) | O conteúdo de `~/.codex/auth.json`, depois do `codex login` |
| API key da Anthropic | A chave |
| API key da OpenAI | A chave |
| Gateway compatível com a Anthropic | O endereço e a chave dele |

A conexão é sua: ela responde às suas perguntas e às de mais ninguém. É criptografada antes de ser guardada e nunca é mostrada de novo.

> Uma assinatura é pessoal. Use-a só para você e confira se os termos do seu provedor permitem esse uso.

Para o Codex, faça login especificamente para o Kiboop. A sessão é renovada dentro da plataforma, então a cópia no seu computador deixa de funcionar depois de um tempo.

Uma chave errada não é detectada quando você salva, e sim na primeira pergunta.

## O que ele pode fazer

- **Ler** o que a sua função lê: deployments, stacks, logs, custos e achados.
- **Agir** quando você confirma: ele prepara um plan, um deployment ou um schedule, e você aperta o botão.
- **Explicar** por que uma execução falhou, a partir do log.

## Um gateway em endereço privado

A plataforma só se conecta a endereços `https` públicos. Para usar um gateway na sua própria rede, liste-o na API:

```sh
SLD_ASSISTANT_GATEWAY_ALLOWLIST=litellm:4000
```

## Use seu próprio agente

Qualquer cliente MCP pode ler a plataforma com um token pessoal. Veja [API e MCP](api.md#mcp).
