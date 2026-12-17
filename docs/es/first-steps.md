# Primeros pasos

De una instalación vacía a un primer deployment, en cinco pasos.

## 1. Crea el administrador

Abre el portal. En una instalación nueva te pide crear el administrador, dueño de todo, y después una guía te lleva a tu primer despliegue en cinco pasos. La página se cierra para siempre cuando ya existe un usuario.

Sin navegador, ejecútalo dentro del contenedor de la API. Pide la contraseña y crea `admin`.

```sh
docker compose exec api python first_admin.py                              # Docker Compose
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py   # Kubernetes
```

Si la instalación no está en `localhost`, la página pide además un código, para que nadie se te adelante. Pídelo en el servidor:

```sh
docker compose exec api python -m src.identity.infrastructure.setup_code
```

Si no puedes entrar en el contenedor, sácalo del secreto de la instalación:

```sh
printf first-administrator | openssl dgst -sha256 -hmac "$SLD_SECRET_KEY" -r | cut -c1-20
```

## 2. Pon nombre a tu proyecto

La guía te lo pide: un proyecto reúne tus deployments y tiene entornos, como `dev` y `prod`. Después puedes conectar Git, y es opcional: un repositorio público no necesita nada. Los apartados siguientes son los mismos pasos, sin la guía.

## 3. Conecta una cuenta

En **Proveedores**, añade una cuenta de AWS, Google Cloud, Azure, Kubernetes, SSH o vSphere y enlázala a un entorno. Sus secretos se cifran antes de guardarse, y la API nunca los devuelve.

## 4. Añade un stack

Un stack es una carpeta de un repositorio Git. En **Stacks**, indica el repositorio, la rama, la carpeta y el motor. El nombre empieza por el proveedor: `aws_`, `gcp_`, `azure_`, `k8s_`, `vps_`, `vsphere_` o `custom_`.

Una carpeta de Terraform necesita un `variables.tf`: el formulario del deployment se genera a partir de él.

## 5. Despliega

En **Deployments**, elige el stack, el proyecto y el entorno, rellena el formulario y lanza un plan. Revísalo y haz apply. El log va en vivo, y **Destroy** elimina lo que se creó.

Hay stacks de ejemplo para todos los motores en [`examples/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/examples/localstack).
