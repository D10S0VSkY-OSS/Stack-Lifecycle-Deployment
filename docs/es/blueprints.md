# Blueprints

Un blueprint es una pieza de infraestructura lista para desplegar: alguien la prepara una vez y el resto del equipo rellena un formulario.

## Desplegar uno

1. Abre **Stacks → Blueprints** y busca, o abre **Filtros**: origen, proveedor y motor.
2. Elige una tarjeta y pulsa **Desplegar**. Se abre su formulario.
3. Elige el proyecto y el entorno, rellena el formulario y lanza un plan. Revísalo y aplícalo.

## Qué ves

| Origen | Qué contiene |
| --- | --- |
| Aplicación nueva | Una aplicación de partida: crea su repositorio, su infraestructura y su despliegue automático |
| De tu equipo | Los stacks del workspace que puedes ver |
| De la plataforma | Blueprints que vienen con la plataforma. Al elegir uno se añade a tus stacks, abierto a todos los proyectos |
| Workflow | [Workflows](workflows.md) con los pasos ya conectados |

Los de la plataforma necesitan permiso para añadir stacks y para desplegar.

## Blueprints que vienen con la plataforma

| Blueprint | Qué crea |
| --- | --- |
| `aws_private_bucket` | Un bucket de S3 privado, cifrado y con versiones |
| `aws_static_site` | Un bucket de S3 privado detrás de CloudFront, por HTTPS |
| `azure_storage` | Una cuenta de almacenamiento con un contenedor privado, cerrada salvo a las direcciones que indiques |
| `gcp_web_service` | Un contenedor en Cloud Run, privado salvo que digas lo contrario |
| `k8s_web_app` | Un Deployment y un Service |

Crean recursos en tu cuenta, y tu proveedor los cobra. Su código está en [`blueprints/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/blueprints): para cambiar uno, copia la carpeta a un repositorio tuyo y añádela como stack. La plataforma necesita llegar a github.com para leerlos.

## Crear una aplicación

Hay cuatro para empezar: una web con Next.js, una API en Python, una API en Node y páginas estáticas. Hoy van a GitHub y a Google Cloud Run.

1. En **Integraciones**, añade un token de GitHub. Uno clásico necesita los permisos `repo` y `workflow`; uno detallado, escritura en Administration, Contents y Workflows.
2. Elige la aplicación, pulsa **Crear aplicación** y ponle nombre. La plataforma crea un repositorio privado con el código en `app/` y el Terraform en `infra/`, y añade `infra/` como el stack `gcp-<nombre>`.
3. Despliega ese stack. El servicio responde con una página de muestra.
4. Copia la salida `google_cloud` del despliegue. En GitHub, crea con ella la **variable** de Actions `GOOGLE_CLOUD`. No es un secreto.
5. Ejecuta el workflow **Deploy**. Desde entonces, cada push a `app/` despliega la aplicación.

GitHub entra en Google con una identidad propia, solo desde ese repositorio y su rama principal: no se guarda ninguna clave. El servicio es privado hasta que actives `public`.

- Quien la crea necesita permiso para añadir stacks y para ver integraciones.
- La cuenta de Google Cloud necesita permiso para activar APIs y para gestionar Cloud Run, Artifact Registry, cuentas de servicio y grupos de identidades.
- El token también viaja al worker en cada despliegue que clona un repositorio de ese servidor. Usa uno solo para la plataforma, limitado a la organización donde crea.
- Si algo falla a medias, el repositorio no se borra: el mensaje da su dirección y el paso que falló.

## Publica los tuyos

Cada stack es un blueprint. Pon cada uno en una carpeta de un repositorio de Git y usa **Importar desde Git** para registrar varios a la vez. Para que sea fácil elegirlo y rellenarlo:

- Escribe una descripción y elige un icono y etiquetas: el buscador las lee.
- En la página del stack, ordena su formulario: secciones, nombres, ayuda, listas de valores y valores por defecto.
- Elige qué proyectos pueden usarlo.
