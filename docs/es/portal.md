# Por el portal

Para qué sirve cada sección y quién puede usarla.

| Sección | Qué haces allí |
| --- | --- |
| Deployments | Plan, apply, destroy y comprobación de drift. Cada uno conserva su log, su coste estimado y su historial. |
| Stacks | Registra las carpetas de Git que se pueden desplegar y elige qué proyectos pueden usarlas. |
| [Blueprints](blueprints.md) | Elige una pieza lista, rellena su formulario y despliégala. |
| [Workflows](workflows.md) | Despliega varios stacks en orden, con aprobaciones. |
| Programaciones | Ejecuta un deployment, una comprobación de drift, una política o un escaneo según un calendario. |
| Proveedores | Conecta cuentas cloud, clústeres y servidores. |
| [Kubernetes](clusters.md) | Mira y gestiona lo que se ejecuta en Kubernetes. |
| Integraciones | Guarda los tokens de GitHub, GitLab, Jira y otros. Los repositorios privados los usan. |
| Escaneos (Pro) | Revisa el código de tus stacks y la postura de tus cuentas cloud, una vez o cada día. Un hallazgo con arreglo conocido lleva a su regla. |
| Gobernanza (Pro) | Vigila una cuenta con reglas listas, de seguridad o de coste. Solo avisan hasta que eliges corregir, y para borrar hay que escribir el nombre de la cuenta. Corregir necesita un rol que lo permita. |
| FinOps | Compara presupuestos con gasto y revisa ahorros. |

## Roles

Un rol se aplica donde lo concedes: un workspace, un proyecto o un entorno.

| Rol | Puede |
| --- | --- |
| Owner | Todo en el workspace |
| Administrador | Gestionar stacks, deployments, miembros e integraciones |
| Developer | Desplegar y leer |
| Service | Desplegar y leer, para scripts y API keys |
| FinOps | Gestionar presupuestos y costes, y leer |
| Auditor | Solo lectura |
| Viewer | Solo lectura, donde se le concede |

Puedes crear tus propios roles en **Roles**.

## Exportar a CSV

El [cliente de terminal](api.md#cliente-de-terminal) escribe deployments, stacks, tareas, actividad o usuarios en un archivo, con solo las filas que puedes ver:

```sh
SLD_TOKEN=... ./sld-cli export deployments deployments.csv
```
