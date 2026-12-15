# Arquitetura

Pequenos serviços em torno de uma API que é dona das regras. As pessoas acessam o portal; todo o resto fica por dentro.

```text
 browser ──► web ──► api ──► postgres
                      │  └──► redis / rabbitmq ──► worker ──► your clouds
 your agents ► mcp ───┘                              │
                                                     ▼
                    schedule ──► queue         remote-state ──► disk or bucket
```

- **web** mantém a sessão e chama a API em nome do navegador.
- **api** decide quem pode fazer o quê e enfileira os jobs.
- **worker** clona o repositório e roda o engine: Terraform, OpenTofu, Terragrunt, Pulumi, CloudFormation, CDK, Ansible, Helm ou Kustomize.
- **remote-state** é o backend HTTP do Terraform. Um job só alcança o próprio state.
- **schedule** dispara o que está na hora.
- **mcp** oferece aos agentes ferramentas somente leitura, com as permissões de quem pergunta.

O que cada edição executa está em [edições](editions.md).

## Dentro da API

O código é organizado por área de negócio: `deploy`, `stacks`, `workflows`, `tenancy`, `identity`, `cloud_accounts`, `clusters`, `budgets`, `scans` e outras. Cada uma tem as mesmas três camadas:

| Camada | Contém | Pode importar |
| --- | --- | --- |
| `domain` | Entidades, value objects e as regras que sempre devem valer | Nada de fora |
| `application` | Casos de uso, os dados que recebem e devolvem, e as portas de que precisam | `domain` |
| `infrastructure` | Rotas HTTP, repositórios SQL, a fila, chamadas a outros sistemas | Ambas |

Um caso de uso pede o que precisa por uma porta, como um repositório, e a infraestrutura fornece o adaptador. O `test_unit/test_architecture.py` falha quando um import aponta para o lado errado.

Os backends de state do remote-state funcionam do mesmo jeito: uma porta, `ObjectStore`, com um adaptador para disco, S3, Cloud Storage, Blob Storage e MongoDB.

## Contribua

O [`DEVELOP.md`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/DEVELOP.md) explica como rodar os serviços a partir do código-fonte.
