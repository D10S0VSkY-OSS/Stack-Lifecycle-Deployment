# Arquitectura

Servicios pequeños alrededor de una API que es dueña de las reglas. Las personas llegan al portal; todo lo demás queda dentro.

```text
 browser ──► web ──► api ──► postgres
                      │  └──► redis / rabbitmq ──► worker ──► your clouds
 your agents ► mcp ───┘                              │
                                                     ▼
                    schedule ──► queue         remote-state ──► disk or bucket
```

- **web** guarda la sesión y llama a la API en nombre del navegador.
- **api** decide quién puede hacer qué y encola los jobs.
- **worker** clona el repositorio y ejecuta el motor: Terraform, OpenTofu, Terragrunt, Pulumi, CloudFormation, CDK, Ansible, Helm o Kustomize.
- **remote-state** es el backend HTTP de Terraform. Un job solo puede llegar a su propio state.
- **schedule** lanza lo que toca.
- **mcp** da a los agentes herramientas de solo lectura, con los permisos de quien pregunta.

Lo que ejecuta cada edición está en [editions](editions.md).

## Dentro de la API

El código se organiza por área de negocio: `deploy`, `stacks`, `workflows`, `tenancy`, `identity`, `cloud_accounts`, `clusters`, `budgets`, `scans` y otras. Cada una tiene las mismas tres capas:

| Capa | Contiene | Puede importar |
| --- | --- | --- |
| `domain` | Entidades, objetos de valor y las reglas que deben cumplirse siempre | Nada de fuera |
| `application` | Casos de uso, los datos que reciben y devuelven, y los puertos que necesitan | `domain` |
| `infrastructure` | Rutas HTTP, repositorios SQL, la cola, llamadas a otros sistemas | Ambas |

Un caso de uso pide lo que necesita a través de un puerto, como un repositorio, y la infraestructura aporta el adaptador. `test_unit/test_architecture.py` falla cuando un import apunta en la dirección equivocada.

Los backends de state de remote-state funcionan igual: un puerto, `ObjectStore`, con un adaptador para disco, S3, Cloud Storage, Blob Storage y MongoDB.

## Trabaja en ello

[`DEVELOP.md`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/DEVELOP.md) explica cómo ejecutar los servicios desde el código fuente.
