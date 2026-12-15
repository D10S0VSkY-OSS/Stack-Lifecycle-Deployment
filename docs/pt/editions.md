# Edições

As duas edições são o mesmo código open source e as mesmas imagens. A Light roda menos serviços; a Pro adiciona scans de segurança, políticas e uma fila durável.

| | Light | Pro |
| --- | --- | --- |
| Deployments, workflows, schedules, drift | Sim | Sim |
| Workspaces, funções, single sign-on | Sim | Sim |
| Orçamentos e estimativas de custo | Sim | Sim |
| Assistente, API e MCP | Sim | Sim |
| Clusters Kubernetes | Sim | Sim |
| Scans de postura das contas cloud | Não | Sim |
| Scans de IaC | Não | Sim |
| Políticas de governança agendadas | Não | Sim |
| Políticas OPA que podem barrar um deployment | Não | Sim |
| Fila | Redis | RabbitMQ (Redis nas clouds gerenciadas) |
| Serviços | 8 | 11 |
| Memória em repouso | Cerca de 1 GB | Cerca de 1,2 GB |

Um plan ou um apply precisa de mais memória enquanto roda: reserve 4 GB para a light e 8 GB para a Pro.

## O que roda

| Serviço | Imagem | Light | Pro | O que faz |
| --- | --- | --- | --- | --- |
| web | `sld-web` | Sim | Sim | O portal. O único serviço que as pessoas acessam. |
| api | `sld-api` | Sim | Sim | Regras, permissões e dados. Faz a migração do banco ao iniciar. |
| schedule | `sld-api` | Sim | Sim | Dispara o que está na hora. |
| worker | `sld-worker` | Sim | Sim | Roda o Terraform e os demais engines. |
| remote-state | `sld-remote-state` | Sim | Sim | States do Terraform, com locks e histórico. |
| mcp | `sld-mcp` | Sim | Sim | Ferramentas somente leitura para o assistente e para os seus próprios agentes. |
| postgres | `postgres` | Sim | Sim | O banco de dados. |
| redis | `redis` | Sim | Sim | Locks, logs ao vivo e, na light, a fila. |
| scanner | `sld-scanner` | Não | Sim | Scans e políticas de governança. |
| opa | `openpolicyagent/opa` | Não | Sim | Avalia as suas políticas. |
| rabbitmq | `rabbitmq` | Não | Sim | A fila, mantida em disco. |

## Pedindo um scan à light

A API responde `503` com o código `SCAN_WORKER_DISABLED`. Nada fica esperando em uma fila que ninguém lê.

## Mudar de edição

Os dados ficam onde estão nos dois sentidos. Deixe os jobs em execução terminarem primeiro, porque as duas edições usam filas diferentes.

- **Docker Compose**: defina `COMPOSE_FILE=compose.yaml:compose.pro.yaml` no `.env` e rode `docker compose up -d`. Para voltar, defina como `compose.yaml` e adicione `--remove-orphans`.
- **Kubernetes**: `helm upgrade` com ou sem `-f values-pro.yaml`.
- **Google Cloud, AWS, Azure**: altere `edition` e faça apply.
