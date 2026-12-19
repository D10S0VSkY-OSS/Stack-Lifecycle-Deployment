# Configuração

Tudo é variável de ambiente. Os instaladores definem o necessário; o resto é opcional.

## Onde definir

| Instalação | API e scheduler | Worker |
| --- | --- | --- |
| Docker Compose | `environment` de `api` e `schedule` em `compose.override.yaml` | `environment` de `worker` |
| Kubernetes | `api.extraEnv`, ou `api.extraEnvFrom` para um Secret | `worker.extraEnv` |
| Terraform | `api_env` | Edite `deploy/terraform/platform` |

## Secrets

| Variável | Usada por | O que protege |
| --- | --- | --- |
| `SLD_SECRET_VAULT` | api, schedule, worker, scanner | Credenciais de cloud e conexões pessoais de modelo. **Nunca a altere.** |
| `SLD_SECRET_KEY` | api, schedule, worker | Sessões. Um novo valor desconecta todo mundo. |
| `SLD_REMOTE_STATE_TOKEN` | api, schedule, remote-state | O acesso da API aos states |
| `SLD_STATE_TOKEN_KEY` | api, schedule, remote-state | O token que cada job recebe, válido apenas para o próprio state |
| `SLD_MCP_DELEGATION_KEY` | api, schedule, mcp | Prova de para quem o assistente está lendo |

A plataforma não inicia com um secret ausente, curto ou conhecido.

## Acessar servidores privados

A plataforma se recusa a se conectar a endereços privados, para que ninguém a use para explorar a sua rede. Liste os que você quer liberar:

| Variável | Exemplo | Libera |
| --- | --- | --- |
| `SLD_KUBE_API_ALLOWLIST` | `10.0.0.5:6443` | Servidores da API do Kubernetes |
| `SLD_SSH_HOST_ALLOWLIST` | `10.0.1.20` | Servidores SSH |
| `SLD_VSPHERE_HOST_ALLOWLIST` | `vcenter.corp.local` | vCenters |
| `SLD_GIT_TRUSTED_HOSTS` | `git.corp.local` | Servidores Git via `git://` |

Defina a mesma lista na API e no worker.

## Onde os states do Terraform ficam guardados

`SLD_STORAGE_BACKEND` no remote-state:

| Valor | Defina também |
| --- | --- |
| `local` | Nada: um volume em `/data` |
| `s3` | `SLD_BUCKET`, `AWS_DEFAULT_REGION` e uma role ou chaves |
| `gcp` | `SLD_BUCKET` e uma service account |
| `azure` | `SLD_CONTAINER`, `AZURE_STORAGE_CONNECTION_STRING` |
| `mongodb` | `MONGODB_URL`, `MONGODB_USER`, `MONGODB_PASSWD`: para instalações que já o usam |

Trocar o backend não move os states. Copie-os antes, ou o próximo plan vai querer criar tudo de novo.

## Custo dos planos

Por padrão, o custo de um plano vem de uma pequena tabela interna. Para usar preços de lista reais da AWS, do Azure e do Google Cloud, defina isto na API ou em Configurações:

| Variável | Valor |
| --- | --- |
| `SLD_COST_ESTIMATOR` | `price-api` |
| `SLD_PRICE_API_URL` | O endereço de uma API de preços compatível com o Infracost: `https://…`, ou o nome de um serviço em uma rede interna |
| `SLD_PRICE_API_KEY` | A chave dela |

O worker lê o plano e pede apenas preços, então o plano fica nos seus servidores. Se a API de preços falhar, a tabela interna é usada. São aceitos planos de Terraform, OpenTofu e Terragrunt; com `SLD_JOB_RUNNER=container`, a tabela interna é usada.

## Limites

| Variável | Padrão | O que é |
| --- | --- | --- |
| `SLD_DEPLOY_TMOUT` | `7200` | Segundos que um job pode levar |
| `SLD_GIT_TMOUT` | `60` | Segundos para clonar um repositório |
| `SLD_MCP_TOKEN_DAYS` | `90` | Vida de um token MCP pessoal |
