# Primeros pasos

De una instalación vacía a un primer deployment, en cinco pasos.

## 1. Crea el administrador

Ejecútalo dentro del contenedor de la API. Pide la contraseña, y la plataforma lo rechaza cuando ya existe un administrador.

```sh
docker compose exec api python first_admin.py                              # Docker Compose
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py   # Kubernetes
```

Inicia sesión como `admin`.

## 2. Crea un workspace

El portal te lo pide la primera vez. Un workspace contiene proyectos, y cada proyecto tiene entornos, como `dev` y `prod`.

## 3. Conecta una cuenta

En **Proveedores**, añade una cuenta de AWS, Google Cloud, Azure, Kubernetes, SSH o vSphere y enlázala a un entorno. Sus secretos se cifran antes de guardarse, y la API nunca los devuelve.

## 4. Añade un stack

Un stack es una carpeta de un repositorio Git. En **Stacks**, indica el repositorio, la rama, la carpeta y el motor. El nombre empieza por el proveedor: `aws_`, `gcp_`, `azure_`, `k8s_`, `vps_`, `vsphere_` o `custom_`.

Una carpeta de Terraform necesita un `variables.tf`: el formulario del deployment se genera a partir de él.

## 5. Despliega

En **Deployments**, elige el stack, el proyecto y el entorno, rellena el formulario y lanza un plan. Revísalo y haz apply. El log va en vivo, y **Destroy** elimina lo que se creó.

Hay stacks de ejemplo para todos los motores en [`examples/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/examples/localstack).
