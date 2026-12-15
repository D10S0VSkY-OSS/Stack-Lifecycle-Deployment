# AWS

ECS en Fargate para todos los servicios, con RDS, ElastiCache y S3. No hay máquinas que mantener.

> Estos archivos pasan `terraform validate`. El proyecto todavía no los ha aplicado en una cuenta real: pruébalos antes en una cuenta de test y [abre una issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) con lo que encuentres.

| Parte | Dónde se ejecuta |
| --- | --- |
| web | Servicio ECS detrás de un Application Load Balancer con tu certificado |
| api, worker, schedule, remote-state, mcp, scanner, opa | Servicios ECS en subredes privadas, unidos por Service Connect |
| Base de datos | RDS para PostgreSQL 16, cifrada, siete días de backups |
| Cola y caché | ElastiCache para Redis |
| States de Terraform | Bucket de S3 con versiones |
| Secretos | Secrets Manager |

Solo remote-state puede leer el bucket de states. Un deployment usa la cuenta que su proyecto tiene en **Proveedores**, nunca una identidad de la plataforma.

## Instalación

Necesitas Terraform 1.5 o posterior, credenciales de la cuenta y un certificado en ACM para la dirección del portal, en la misma región.

```sh
cd deploy/terraform/aws
cat > terraform.tfvars <<'VARS'
region          = "eu-west-1"
public_url      = "https://cloudstack.example.com"
certificate_arn = "arn:aws:acm:eu-west-1:111122223333:certificate/..."
edition         = "light"        # o "pro"
VARS
terraform init
terraform apply
terraform output load_balancer
```

Apunta el DNS de tu dirección al output `load_balancer`.

`terraform.tfstate` contiene los secretos generados, incluida la clave del vault. Guárdalo en un [backend](https://developer.hashicorp.com/terraform/language/backend) privado y cifrado, y haz copia de seguridad.

## Crear el administrador

Necesitas el [plugin Session Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html) de la AWS CLI.

```sh
task=$(aws ecs list-tasks --cluster cloudstack --service-name api --query 'taskArns[0]' --output text)
aws ecs execute-command --cluster cloudstack --task "$task" --container api \
  --interactive --command "python first_admin.py"
```

## Conviene saber

- **Desplegar una versión nueva puede cortar un job.** Fargate da dos minutos a un contenedor para detenerse. Cambia el worker cuando no se esté ejecutando nada.
- **Los jobs se ejecutan junto a la clave del vault**, dentro del worker. Consulta [security](security.md).
- **Coste**: el balanceador de carga, el NAT gateway, la base de datos, Redis y una tarea por servicio están siempre encendidos.
- Para borrarlo todo, define `deletion_protection = false`, haz apply, vacía el bucket y ejecuta `terraform destroy`. La clave del vault también está protegida: quita antes su `prevent_destroy`.
