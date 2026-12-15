# Seguridad y backups

Qué protege la plataforma, qué deja en tus manos y las dos cosas que nunca debes perder.

## Haz backup de estas dos

1. **`SLD_SECRET_VAULT`.** Sin ella, las credenciales cloud guardadas no se pueden leer, ni siquiera desde un backup de la base de datos.
2. **Los states de Terraform.** Son el vínculo entre la plataforma y lo que desplegó. Usa un bucket con versiones o copia el volumen.

Después haz backup de Postgres, como harías con cualquier base de datos.

## Quién puede leer las credenciales cloud

Los jobs se ejecutan dentro del worker, que guarda la clave del vault. Terraform ejecuta el código del stack, así que **quien pueda desplegar un stack escrito por él puede leer las credenciales que el worker es capaz de abrir**. Esto es correcto para un equipo que confía en sus miembros, e incorrecto para desconocidos.

Para un aislamiento más fuerte, el worker puede ejecutar cada job en su propio contenedor, sin la clave del vault y con una red filtrada (`SLD_JOB_RUNNER=container`). Necesita acceso a un daemon de Docker. [`play-with-sld/docker`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/play-with-sld/docker) incluye el egress proxy que lo acompaña. Con `SLD_SAAS_MODE=true`, la plataforma se niega a ejecutar jobs dentro del worker.

## Qué está ya cerrado

- Solo se publica el portal. La API, la base de datos y la cola quedan en la red interna.
- El navegador nunca guarda un token de la API: el portal lo mantiene en una cookie que los scripts no pueden leer.
- Las credenciales son de solo escritura. La API las guarda cifradas y nunca las devuelve.
- Cada job recibe un token para su propio state, que caduca.
- Las conexiones a direcciones privadas se rechazan salvo que las [incluyas en la lista](configuration.md#acceder-a-servidores-privados).
- Los contenedores de la plataforma se ejecutan sin root.

## Seguridad a nivel de fila

Postgres también puede imponer la separación entre workspaces. Crea un segundo rol que no sea dueño de las tablas, úsalo como usuario normal e indica la dirección del dueño en `SLD_DB_OWNER_URL`. La API configura las políticas al arrancar.

## Informar de una vulnerabilidad

Usa el [informe privado](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/security/advisories/new) de GitHub, no una issue pública.
