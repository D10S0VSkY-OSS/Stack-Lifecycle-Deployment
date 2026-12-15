# Azure

Container Apps para todos os serviços, com PostgreSQL Flexible Server e Blob Storage. Não há máquinas para cuidar.

> Estes arquivos passam no `terraform validate`. O projeto ainda não os aplicou em uma conta real: teste-os primeiro em uma conta de teste e [abra uma issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) com o que encontrar.

| Parte | Onde roda |
| --- | --- |
| web | Container App, aberto para a internet |
| api, worker, schedule, remote-state, mcp, scanner, opa | Container Apps, acessíveis apenas dentro do ambiente |
| Banco de dados | PostgreSQL Flexible Server 16 em uma sub-rede própria |
| Fila e cache | Redis em um Container App |
| States do Terraform | Contêiner Blob com versionamento |
| Secrets | Secrets do Container Apps |

O Redis gerenciado do Azure sempre exige senha e TLS, o que a plataforma ainda não suporta. O Redis roda como mais um contêiner: se ele reiniciar, os jobs que estavam esperando na fila precisam ser iniciados de novo.

## Instalação

Você precisa de uma assinatura (subscription), da CLI `az` e do Terraform 1.5 ou posterior.

```sh
az login
az provider register --namespace Microsoft.App
cd deploy/terraform/azure
cat > terraform.tfvars <<'VARS'
subscription_id = "00000000-0000-0000-0000-000000000000"
location        = "westeurope"
edition         = "light"        # ou "pro"
VARS
terraform init
terraform apply
terraform output url
```

O `terraform.tfstate` guarda os secrets gerados, incluindo a chave do vault. Mantenha-o em um [backend](https://developer.hashicorp.com/terraform/language/backend) privado e criptografado, e faça backup dele.

## Crie o administrador

```sh
az containerapp exec --resource-group cloudstack --name cloudstack-api \
  --command "python first_admin.py"
```

## Seu próprio domínio

Defina `public_url = "https://cloudstack.example.com"`, faça apply e adicione o domínio personalizado ao app `cloudstack-web`.

## Bom saber

- **Implantar uma nova versão pode interromper um job longo.** Um contêiner tem dez minutos para parar. Troque o worker quando nada estiver rodando.
- **Os jobs rodam ao lado da chave do vault**, dentro do worker. Veja [segurança](security.md).
- **Custo**: o banco de dados e uma réplica de cada app ficam sempre ligados.
- Para apagar tudo, defina `deletion_protection = false`, faça apply e rode `terraform destroy`. A chave do vault também é protegida: remova antes o `prevent_destroy` dela.
