# Kubernetes clusters

The **Kubernetes** page shows what runs in a workspace's clusters and makes a few
changes: scale, rolling restart, delete a pod and server-side apply. Pod logs open in
the right-hand logs panel, as deployment logs do. The API calls the cluster directly
(`src/clusters`).

## Adding a cluster

A cluster is a **Kubernetes account in Providers** (Providers → Kubernetes): the same
account browses the cluster here and runs the helm and kustomize engines. Adding,
changing and removing it happen there, under `cloud-accounts:write`. It is three
values, never a kubeconfig, because kubeconfig exec and auth-provider plugins run
commands:

| Field | What it is |
|-------|------------|
| API server | `https://host[:port]`, no path |
| CA certificate | PEM, 1 to 5 certificates. The server must chain to it; the system CAs are not used. |
| Token | Bearer token of a service account. It is stored sealed (`SLD_SECRET_VAULT`) and never returned. Changing the server or the CA needs the token again. |

The token's RBAC decides what kiboUp Cloudstack AI can do. A read-only role (`view` plus
`list` on secrets for Helm releases) is enough for the read tabs. Scale, restart,
delete pod and apply need write verbs on those objects.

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

## Network rules (SSRF)

- The server must resolve only to public addresses.
- A private server (kind, an internal load balancer) must be listed by the operator
  in `SLD_KUBE_API_ALLOWLIST` (`host` or `host:port`, comma separated).
- The call goes to the address that was checked, with TLS verified against the
  cluster's CA and host name. No redirects and no proxy are followed.
- Answers are capped at 16 MiB, and the timeout is 5 s to connect and 20 s to read.

## Permissions

| Permission | Allows | Granted by |
|------------|--------|------------|
| `clusters:read` | Every tab; pod logs also need `cloud-accounts:use` | every role that reads |
| `clusters:operate` | Scale, restart, delete pod | `deploy` |
| `clusters:apply` | Apply any manifest and run commands in pods (console), with the token's rights | no system role: owners and custom roles |

Pod logs, scale, restart, delete pod and apply act with the account's token, so they
also need `cloud-accounts:use` (granted by `deploy`).

Clusters are workspace-wide here: the account's project and environment bindings
choose which deployments use it, not who may browse it. Every change is
written to the activity log.

## What it shows

- **Objects of any kind in the catalogue.** The catalogue is in
  `src/clusters/domain/kinds.py` and `addon_kinds.py`. A kind whose CRD the cluster
  lacks reads as "not installed".
- **Secrets and config maps:** key names only; values never leave the API.
- **Helm releases:** read from Helm's release secrets. Only the chart name, version
  and app version come out of them, never the values. A release kiboUp Cloudstack AI deployed carries
  the label `sld-deployment` and links to its deployment; the others read "Outside
  kiboUp Cloudstack AI". Charts are deployed from a stack, never from this page.
- **Usage:** read from `metrics.k8s.io`, when a metrics server runs.
- **Add-ons:** detected by the API group they serve or by the workload they run
  (`src/clusters/domain/catalog.py`): node autoscaling, DNS, certificates, secret
  sync, ingress, Gateway API, admission policies, image vulnerabilities, cost,
  metrics and alert rules. The UI names the capability, not the product.

## Deploying charts and kustomizations

The cluster view above is for looking and quick fixes. To keep a chart or a
kustomization deployed, with plans, history and destroy, it becomes a stack:

1. In **Providers → Kubernetes**, add an account with the same server, CA and
   token, and bind it to the project and environment.
2. Create a stack named `k8s_…` with engine `helm` (a folder with `Chart.yaml`) or
   `kustomize` (a folder with `kustomization.yaml`). Importing a repository
   detects both and suggests the name. A helm stack can also take its chart from a
   chart repository: engine options `repository` (https), `chart` (the chart's
   name) and `version`. That needs the container runner, whose egress proxy checks
   each connection helm makes.
3. Deploy it as any other stack. Helm variables become values; Kustomize takes
   none. Both destroy; neither detects drift.

The worker writes its own kubeconfig from the account (pinned address and CA, no
exec plugins). It needs the same `SLD_KUBE_API_ALLOWLIST` as the API for a private
cluster. Engine options and limits: `sld-worker/CONTRACT.md`. Examples:
`examples/localstack/k8s-helm-hello` and `k8s-kustomize-hello`.

## Local lab (kind)

```sh
kind create cluster --name lab
docker network connect kind cloudstack-api-1   # again after recreating the API
```

Set `SLD_KUBE_API_ALLOWLIST=lab-control-plane:6443` in the API and the worker.

## Pod console

**Console** on a pod opens the right-hand panel and runs one command at a time in a
container: its stdout, stderr and exit code come back. There is no terminal and no
stdin, and no shell unless you write one (`sh -c '…'`); a command stops after 20 s
and output is capped at 256 KiB. It needs `clusters:apply` and `cloud-accounts:use`,
and each command is written to the activity log.

