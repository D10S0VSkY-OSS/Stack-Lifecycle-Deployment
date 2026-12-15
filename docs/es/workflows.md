# Workflows

Un workflow despliega varios stacks en orden, con aprobaciones y condiciones entre medias.

## Constrúyelo

En **Workflows**, crea uno y añade pasos. Un paso se ejecuta cuando han terminado los pasos que necesita, y los pasos que no dependen entre sí se ejecutan a la vez.

| Paso | Qué hace |
| --- | --- |
| Stack | Despliega un stack en un proyecto y un entorno |
| Approval | Espera a una persona |
| Condition | Compara un output de un paso anterior y abre una rama |
| Join | Espera a varias ramas |
| Delay | Espera, hasta siete días |
| Rollback | Destruye lo que desplegó un paso anterior |
| Trigger | Marca dónde empieza el run |
| Notify | Envía un mensaje a tus integraciones |

## Pasar valores entre pasos

Una variable puede tomar un output de un paso anterior con `${step.outputs.name}`, por ejemplo la dirección de un servidor que Terraform creó para el paso de Ansible que lo configura. Consulta [Ansible por SSH](ansible.md).

## Cuando algo falla

- Los pasos que lo necesitaban no se ejecutan, y el run se marca como fallido.
- Un paso se puede marcar para que se ejecute solo si hay un fallo, como un rollback o un mensaje.
- Un paso fallido se puede reintentar sin empezar de nuevo.

## Mantén el run en marcha

Un run pasa a su siguiente paso cuando algo le pide avanzar. La página **Workflows** lo hace mientras está abierta. Si nadie tiene la página abierta, el paso en curso termina y el siguiente espera, incluidos los delays, hasta que alguien la abra o un script llame a `advances`.

## Desde la API

| Llamada | Bajo `/api/v2/workspaces/{ws}` |
| --- | --- |
| Crear o listar | `POST`, `GET /workflows` |
| Iniciar un run | `POST /workflows/{id}/runs` |
| Leer un run y sus pasos | `GET /workflow-runs/{id}` |
| Mover el run a su siguiente paso; llámala cada pocos segundos | `POST /workflow-runs/{id}/advances` |
| Aprobar o rechazar un paso | `POST /workflow-runs/{id}/nodes/{key}/approvals`, `/rejections` |
| Reintentar un paso | `POST /workflow-runs/{id}/nodes/{key}/retries` |
| Cancelar | `POST /workflow-runs/{id}/cancellation` |
