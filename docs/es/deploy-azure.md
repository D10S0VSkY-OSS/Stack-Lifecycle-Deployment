# Azure

Container Apps para todos los servicios, con PostgreSQL Flexible Server y Blob Storage. No hay máquinas que mantener.

> Estos archivos pasan `terraform validate`. El proyecto todavía no los ha aplicado en una cuenta real: pruébalos antes en una cuenta de test y [abre una issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) con lo que encuentres.

| Parte | Dónde se ejecuta |
| --- | --- |
| web | Container App, abierta a internet |
| api, worker, schedule, remote-state, mcp, scanner, opa | Container Apps, accesibles solo dentro del entorno |
| Base de datos | PostgreSQL Flexible Server 16 en su propia subred |
| Cola y caché | Redis en una Container App |
| States de Terraform | Contenedor de Blob con versiones |
| Secretos | Secretos de Container Apps |

El Redis gestionado de Azure siempre exige contraseña y TLS, algo que la plataforma aún no admite. En su lugar, Redis se ejecuta como un contenedor más: si se reinicia, hay que volver a lanzar los jobs que esperaban en la cola.

## Instalación

Necesitas una suscripción, la CLI `az` y Terraform 1.5 o posterior.

```sh
az login
az provider register --namespace Microsoft.App
cd deploy/terraform/azure
cat > terraform.tfvars <<'VARS'
subscription_id = "00000000-0000-0000-0000-000000000000"
location        = "westeurope"
edition         = "light"        # o "pro"
VARS
terraform init
terraform apply
terraform output url
```

`terraform.tfstate` contiene los secretos generados, incluida la clave del vault. Guárdalo en un [backend](https://developer.hashicorp.com/terraform/language/backend) privado y cifrado, y haz copia de seguridad.

## Crear el administrador

```sh
az containerapp exec --resource-group cloudstack --name cloudstack-api \
  --command "python first_admin.py"
```

## Tu propio dominio

Define `public_url = "https://cloudstack.example.com"`, haz apply y añade el dominio personalizado a la app `cloudstack-web`.

## Conviene saber

- **Desplegar una versión nueva puede cortar un job largo.** Un contenedor tiene diez minutos para detenerse. Cambia el worker cuando no se esté ejecutando nada.
- **Los jobs se ejecutan junto a la clave del vault**, dentro del worker. Consulta [security](security.md).
- **Coste**: la base de datos y una réplica de cada app están siempre encendidas.
- Para borrarlo todo, define `deletion_protection = false`, haz apply y ejecuta `terraform destroy`. La clave del vault también está protegida: quita antes su `prevent_destroy`.
