# Clústeres de Kubernetes

La página **Kubernetes** muestra lo que se ejecuta en los clústeres de un workspace y permite hacer unos
pocos cambios: escalar, reinicio progresivo, borrar un pod y server-side apply. Los logs de los pods se abren en
el panel de logs de la derecha, igual que los de los deployments. La API llama al clúster directamente
(`src/clusters`).

## Añadir un clúster

Un clúster es una **cuenta de Kubernetes en Proveedores** (Proveedores → Kubernetes): la misma
cuenta explora el clúster aquí y ejecuta los motores helm y kustomize. Añadirla,
cambiarla y quitarla se hace allí, con el permiso `cloud-accounts:write`. Son tres
valores, nunca un kubeconfig, porque los plugins exec y auth-provider del kubeconfig ejecutan
comandos:

| Campo | Qué es |
|-------|--------|
| API server | `https://host[:port]`, sin ruta |
| CA certificate | PEM, de 1 a 5 certificados. El servidor debe encadenar con él; no se usan las CA del sistema. |
| Token | Bearer token de una service account. Se guarda sellado (`SLD_SECRET_VAULT`) y nunca se devuelve. Cambiar el servidor o la CA exige volver a dar el token. |

El RBAC del token decide qué puede hacer kiboUp Cloudstack AI. Un rol de solo lectura (`view` más
`list` sobre secrets para las releases de Helm) basta para las pestañas de lectura.
Escalar, reiniciar, borrar pod y apply necesitan verbos de escritura sobre esos objetos.

```sh
kubectl -n kube-system create serviceaccount sld
kubectl create clusterrolebinding sld-view --clusterrole=view --serviceaccount=kube-system:sld
kubectl -n kube-system apply -f - <<'EOF'
apiVersion: v1
kind: Secret
metadata: {name: sld-token, annotations: {kubernetes.io/service-account.name: sld}}
type: kubernetes.io/service-account-token
EOF
kubectl -n kube-system get secret sld-token -o jsonpath='{.data.token}' | base64 -d
```

## Reglas de red (SSRF)

- El servidor debe resolver solo a direcciones públicas.
- Un servidor privado (kind, un balanceador de carga interno) debe estar listado por el operador
  en `SLD_KUBE_API_ALLOWLIST` (`host` o `host:port`, separados por comas).
- La llamada va a la dirección que se comprobó, con TLS verificado contra la CA
  y el nombre de host del clúster. No se siguen redirecciones ni proxies.
- Las respuestas se limitan a 16 MiB, y el timeout es de 5 s para conectar y 20 s para leer.

## Permisos

| Permiso | Permite | Lo concede |
|---------|---------|------------|
| `clusters:read` | Todas las pestañas; los logs de pods además necesitan `cloud-accounts:use` | todo rol que lee |
| `clusters:operate` | Escalar, reiniciar, borrar pod | `deploy` |
| `clusters:apply` | Aplicar cualquier manifiesto y ejecutar comandos en pods (consola), con los derechos del token | ningún rol del sistema: propietarios y roles personalizados |

Los logs de pods, escalar, reiniciar, borrar pod y apply actúan con el token de la cuenta, así que
también necesitan `cloud-accounts:use` (que concede `deploy`).

Aquí los clústeres son de todo el workspace: los enlaces de la cuenta con proyectos y entornos
eligen qué deployments la usan, no quién puede explorarla. Cada cambio se
escribe en el registro de actividad.

## Qué muestra

- **Objetos de cualquier tipo del catálogo.** El catálogo está en
  `src/clusters/domain/kinds.py` y `addon_kinds.py`. Un tipo cuyo CRD no existe en el clúster
  aparece como «no instalado».
- **Secrets y config maps:** solo los nombres de las claves; los valores nunca salen de la API.
- **Releases de Helm:** se leen de los secrets de release de Helm. De ellos solo salen el nombre del chart, la versión
  y la versión de la app, nunca los values. Una release que desplegó kiboUp Cloudstack AI lleva
  la etiqueta `sld-deployment` y enlaza con su deployment; las demás indican «Fuera de
  kiboUp Cloudstack AI». Los charts se despliegan desde un stack, nunca desde esta página.
- **Uso:** se lee de `metrics.k8s.io`, cuando hay un metrics server en marcha.
- **Add-ons:** se detectan por el grupo de API que sirven o por el workload que ejecutan
  (`src/clusters/domain/catalog.py`): autoescalado de nodos, DNS, certificados, sincronización
  de secrets, ingress, Gateway API, políticas de admisión, vulnerabilidades de imágenes, costes,
  métricas y reglas de alertas. La UI nombra la capacidad, no el producto.

## Desplegar charts y kustomizations

La vista del clúster de arriba sirve para mirar y hacer arreglos rápidos. Para mantener un chart o una
kustomization desplegados, con plans, historial y destroy, se convierte en un stack:

1. En **Proveedores → Kubernetes**, añade una cuenta con el mismo servidor, CA y
   token, y enlázala al proyecto y al entorno.
2. Crea un stack llamado `k8s_…` con el motor `helm` (una carpeta con `Chart.yaml`) o
   `kustomize` (una carpeta con `kustomization.yaml`). Al importar un repositorio se
   detectan ambos y se sugiere el nombre. Un stack de helm también puede tomar su chart de un
   repositorio de charts: opciones del motor `repository` (https), `chart` (el nombre
   del chart) y `version`. Eso requiere el container runner, cuyo egress proxy comprueba
   cada conexión que hace helm.
3. Despliégalo como cualquier otro stack. Las variables de Helm se convierten en values; Kustomize no admite
   ninguna. Ambos hacen destroy; ninguno detecta drift.

El worker escribe su propio kubeconfig a partir de la cuenta (dirección y CA fijadas, sin
plugins exec). Para un clúster privado necesita el mismo `SLD_KUBE_API_ALLOWLIST` que la API. Opciones del motor y límites: `sld-worker/CONTRACT.md`. Ejemplos:
`examples/localstack/k8s-helm-hello` y `k8s-kustomize-hello`.

## Laboratorio local (kind)

```sh
kind create cluster --name lab
docker network connect kind cloudstack-api-1   # otra vez tras recrear la API
```

Define `SLD_KUBE_API_ALLOWLIST=lab-control-plane:6443` en la API y en el worker.

## Consola de pods

**Consola** en un pod abre el panel de la derecha y ejecuta un comando cada vez en un
contenedor: vuelven su stdout, su stderr y su código de salida. No hay terminal ni
stdin, y tampoco shell salvo que la escribas tú (`sh -c '…'`); un comando se detiene a los 20 s
y la salida se limita a 256 KiB. Requiere `clusters:apply` y `cloud-accounts:use`,
y cada comando se escribe en el registro de actividad.
