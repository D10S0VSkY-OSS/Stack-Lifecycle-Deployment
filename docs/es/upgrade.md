# Actualizar desde 3.x

La versión 4 es una plataforma nueva con la misma idea. Lee esto antes de tocar una instalación en uso.

## Stack Lifecycle Deployment ahora es Cloud Stack

El proyecto se llamaba Stack Lifecycle Deployment, o SLD, hasta la versión 3. Desde la versión 4 se llama **Cloud Stack**. Es el mismo proyecto, del mismo autor.

El repositorio conserva su dirección, `Stack-Lifecycle-Deployment`, para que sigan funcionando los enlaces y las referencias que ya tienen otros sitios y proyectos. Las imágenes y los ajustes también conservan los prefijos `sld-` y `SLD_`. Lo que sí cambia con la versión 4 está en la lista siguiente.

## Qué ha desaparecido

| En 3.x | En 4.0 |
| --- | --- |
| MySQL | Solo PostgreSQL |
| `sld-dashboard` (Flask) | `sld-web` (Next.js) |
| `sld-schedule` | El servicio `schedule`, de la imagen de la API |
| API `/api/v1` | Solo `/api/v2` |
| `sld_cli.py` | `deploy/compose/init.sh` y `sld-cli` |
| Manifiestos de Kustomize | Chart de Helm |
| Squads | Proyectos, dentro de un workspace |
| Imágenes `latest` | Una versión fija, como `4.0.0`. `latest` se queda en la 3.x para que una instalación antigua no salte sola a la 4.0. |
| Licencia MIT | Apache License 2.0. Las versiones hasta la 3.6 siguen siendo MIT. |

## El camino seguro

Instala la 4.0 junto a la antigua y mueve los stacks uno a uno:

1. Instala la 4.0 con su propia base de datos.
2. Vuelve a añadir las cuentas y los stacks.
3. Para cada deployment, mueve su state de Terraform a la nueva instalación y lanza un plan. Debe indicar que no hay nada que cambiar.
4. Detén la instalación antigua cuando todos los plans estén limpios.

## Reutilizar la base de datos antigua

La API migra el esquema al arrancar: los squads se convierten en proyectos de un primer workspace, y los roles se asignan a los nuevos. Necesita PostgreSQL, así que desde MySQL copia antes los datos con [pgloader](https://pgloader.io/) y ejecuta después [`postgres-post-migrate.sql`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/play-with-sld/migrations/postgres-post-migrate.sql).

> Trabaja sobre una copia y conserva la `SLD_SECRET_VAULT` antigua. Este camino se ha usado entre versiones de desarrollo. No se ha probado desde las versiones 3.x.

La versión 4 se niega a arrancar con las claves de vault y de secret que publicaron los ejemplos antiguos. Si la tuya es una de ellas, sigue el camino seguro.
