# Docker Compose

Una máquina con Docker y Compose 2.24 o posterior. Reserva 4 GB de memoria para Light y 8 GB para Pro.

## Instalación

```sh
git clone https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment.git
cd Stack-Lifecycle-Deployment/deploy/compose
./init.sh light        # o: ./init.sh pro
docker compose up -d
docker compose exec api python first_admin.py
```

Abre <http://localhost:3110> y continúa con los [primeros pasos](first-steps.md).

`init.sh` escribe `.env` con un valor aleatorio nuevo para cada secreto. Nunca sobrescribe uno existente.

> Haz copia de seguridad de `.env`. Sin su `SLD_SECRET_VAULT`, las credenciales cloud de la base de datos no se pueden volver a leer.

Para construir las imágenes desde el código fuente en lugar de descargarlas, ejecuta `docker compose up -d --build`.

## Ponlo en un dominio

El portal escucha en `127.0.0.1:3110`, y no se publica ningún otro servicio. Pon delante un reverse proxy con TLS e indica a la plataforma su dirección:

```sh
# .env
SLD_PUBLIC_URL=https://cloudstack.example.com
```

Con Caddy, toda la configuración es:

```text
cloudstack.example.com {
    reverse_proxy 127.0.0.1:3110
}
```

Ejecuta `docker compose up -d` otra vez. Con una dirección `https`, la cookie de sesión solo se envía por TLS.

## Ajustes

| Variable | Por defecto | Qué es |
| --- | --- | --- |
| `SLD_PUBLIC_URL` | `http://localhost:3110` | La dirección que abre la gente |
| `SLD_WEB_BIND` | `127.0.0.1:3110` | Dónde escucha el portal |
| `SLD_VERSION` | `4.0.0` | Versión de las imágenes |
| `SLD_REGISTRY` | `d10s0vsky` | Tu propio registry, si replicas las imágenes |

Para cualquier otra cosa, como single sign-on o clústeres privados, añade un `compose.override.yaml` y ponlo el último en `COMPOSE_FILE`. Consulta [configuration](configuration.md).

## Backup y actualización

```sh
docker compose exec postgres pg_dump -U cloudstack cloudstack > cloudstack.sql
docker compose cp remote-state:/data ./states
```

Para actualizar, haz un backup, cambia `SLD_VERSION` y ejecuta `docker compose up -d`. La API migra la base de datos al arrancar.
