# Google Cloud

Cloud Run para todos los servicios, con Cloud SQL, Memorystore y un bucket. No hay máquinas que mantener.

> Estos archivos pasan `terraform validate`. El proyecto todavía no los ha aplicado en una cuenta real: pruébalos antes en una cuenta de test y [abre una issue](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/issues) con lo que encuentres.

| Parte | Dónde se ejecuta |
| --- | --- |
| web | Servicio de Cloud Run, abierto a internet |
| api, remote-state, mcp, opa | Servicios de Cloud Run, accesibles solo desde tu red |
| worker, schedule, scanner | Worker pools de Cloud Run: siempre encendidos, sin dirección |
| Base de datos | Cloud SQL para PostgreSQL 16, dirección privada, backups diarios |
| Cola y caché | Memorystore para Redis, dirección privada |
| States de Terraform | Bucket de Cloud Storage con versiones |
| Secretos | Secret Manager |

El portal es un servidor Next.js que guarda la sesión y llama a la API, así que también se ejecuta en Cloud Run y no en un hosting estático. Los workers leen una cola y no responden a peticiones, que es para lo que sirven los worker pools.

## Instalación

Necesitas un proyecto con facturación, la CLI `gcloud` y Terraform 1.5 o posterior.

```sh
gcloud auth application-default login
cd deploy/terraform/gcp
cat > terraform.tfvars <<'VARS'
project_id = "my-project"
region     = "europe-west1"
edition    = "light"        # o "pro"
VARS
terraform init
terraform apply
terraform output url
```

`terraform.tfstate` contiene los secretos generados, incluida la clave del vault. Guárdalo en un [backend](https://developer.hashicorp.com/terraform/language/backend) privado y cifrado, y haz copia de seguridad.

## Crear el administrador

La API no está en internet. Abre una shell en su contenedor:

```sh
gcloud beta run services ssh cloudstack-api --region europe-west1
python first_admin.py
```

## Tu propio dominio

Define `public_url = "https://cloudstack.example.com"`, haz apply y asigna el dominio al servicio `cloudstack-web` con un balanceador de carga o un domain mapping de Cloud Run.

## Conviene saber

- **Desplegar una versión nueva puede cortar un job.** Cloud Run da 10 segundos a un contenedor para detenerse. Cambia el worker cuando no se esté ejecutando nada.
- **Los jobs se ejecutan junto a la clave del vault**, dentro del worker. Consulta [security](security.md).
- **Coste**: la base de datos, Redis, el NAT gateway y una instancia de cada servicio están siempre encendidos.
- Para borrarlo todo, define `deletion_protection = false`, haz apply, vacía el bucket y ejecuta `terraform destroy`. La clave del vault también está protegida: quita antes su `prevent_destroy`.
