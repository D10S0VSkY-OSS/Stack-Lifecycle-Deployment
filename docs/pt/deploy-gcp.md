# Google Cloud

Cloud Run para todos os serviços, com Cloud SQL, Memorystore e um bucket. Não há máquinas para cuidar.

> Estes arquivos passam no `terraform validate`. O projeto ainda não os aplicou em uma conta real: teste-os primeiro em uma conta de teste e [abra uma issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) com o que encontrar.

| Parte | Onde roda |
| --- | --- |
| web | Serviço Cloud Run, aberto para a internet |
| api, remote-state, mcp, opa | Serviços Cloud Run, acessíveis apenas a partir da sua rede |
| worker, schedule, scanner | Worker pools do Cloud Run: sempre ligados, sem endereço |
| Banco de dados | Cloud SQL for PostgreSQL 16, endereço privado, backups diários |
| Fila e cache | Memorystore for Redis, endereço privado |
| States do Terraform | Bucket do Cloud Storage com versionamento |
| Secrets | Secret Manager |

O portal é um servidor Next.js que mantém a sessão e chama a API, então ele roda no Cloud Run também, e não em um host estático. Os workers leem uma fila e não respondem a requisições, que é para o que os worker pools servem.

## Instalação

Você precisa de um projeto com faturamento, da CLI `gcloud` e do Terraform 1.5 ou posterior.

```sh
gcloud auth application-default login
cd deploy/terraform/gcp
cat > terraform.tfvars <<'VARS'
project_id = "my-project"
region     = "europe-west1"
edition    = "light"        # ou "pro"
VARS
terraform init
terraform apply
terraform output url
```

O `terraform.tfstate` guarda os secrets gerados, incluindo a chave do vault. Mantenha-o em um [backend](https://developer.hashicorp.com/terraform/language/backend) privado e criptografado, e faça backup dele.

## Crie o administrador

A API não está na internet. Abra um shell no contêiner dela:

```sh
gcloud beta run services ssh cloudstack-api --region europe-west1
python first_admin.py
```

## Seu próprio domínio

Defina `public_url = "https://cloudstack.example.com"`, faça apply e mapeie o domínio para o serviço `cloudstack-web` com um load balancer ou um domain mapping do Cloud Run.

## Bom saber

- **Implantar uma nova versão pode interromper um job.** O Cloud Run dá 10 segundos para um contêiner parar. Troque o worker quando nada estiver rodando.
- **Os jobs rodam ao lado da chave do vault**, dentro do worker. Veja [segurança](security.md).
- **Custo**: o banco de dados, o Redis, o NAT gateway e uma instância de cada serviço ficam sempre ligados.
- Para apagar tudo, defina `deletion_protection = false`, faça apply, esvazie o bucket e rode `terraform destroy`. A chave do vault também é protegida: remova antes o `prevent_destroy` dela.
