# AWS

ECS no Fargate para todos os serviços, com RDS, ElastiCache e S3. Não há máquinas para cuidar.

> Estes arquivos passam no `terraform validate`. O projeto ainda não os aplicou em uma conta real: teste-os primeiro em uma conta de teste e [abra uma issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) com o que encontrar.

| Parte | Onde roda |
| --- | --- |
| web | Serviço ECS atrás de um Application Load Balancer com o seu certificado |
| api, worker, schedule, remote-state, mcp, scanner, opa | Serviços ECS em sub-redes privadas, ligados pelo Service Connect |
| Banco de dados | RDS for PostgreSQL 16, criptografado, sete dias de backups |
| Fila e cache | ElastiCache for Redis |
| States do Terraform | Bucket S3 com versionamento |
| Secrets | Secrets Manager |

Apenas o remote-state pode ler o bucket de states. Um deployment usa a conta que o projeto dele tem em **Fornecedores**, nunca uma identidade da plataforma.

## Instalação

Você precisa do Terraform 1.5 ou posterior, de credenciais da conta e de um certificado no ACM para o endereço do portal, na mesma região.

```sh
cd deploy/terraform/aws
cat > terraform.tfvars <<'VARS'
region          = "eu-west-1"
public_url      = "https://cloudstack.example.com"
certificate_arn = "arn:aws:acm:eu-west-1:111122223333:certificate/..."
edition         = "light"        # ou "pro"
VARS
terraform init
terraform apply
terraform output load_balancer
```

Aponte o DNS do seu endereço para o output `load_balancer`.

O `terraform.tfstate` guarda os secrets gerados, incluindo a chave do vault. Mantenha-o em um [backend](https://developer.hashicorp.com/terraform/language/backend) privado e criptografado, e faça backup dele.

## Crie o administrador

Você precisa do [plugin Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html) da AWS CLI.

```sh
task=$(aws ecs list-tasks --cluster cloudstack --service-name api --query 'taskArns[0]' --output text)
aws ecs execute-command --cluster cloudstack --task "$task" --container api \
  --interactive --command "python first_admin.py"
```

## Bom saber

- **Implantar uma nova versão pode interromper um job.** O Fargate dá dois minutos para um contêiner parar. Troque o worker quando nada estiver rodando.
- **Os jobs rodam ao lado da chave do vault**, dentro do worker. Veja [segurança](security.md).
- **Custo**: o load balancer, o NAT gateway, o banco de dados, o Redis e uma task por serviço ficam sempre ligados.
- Para apagar tudo, defina `deletion_protection = false`, faça apply, esvazie o bucket e rode `terraform destroy`. A chave do vault também é protegida: remova antes o `prevent_destroy` dela.
