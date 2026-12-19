# Clusters Kubernetes

La page **Kubernetes** montre ce qui tourne dans les clusters d'un workspace et permet quelques
modifications : scale, rolling restart, suppression d'un pod et server-side apply. Les logs des pods s'ouvrent dans
le panneau de logs de droite, comme ceux des deployments. L'API appelle directement le cluster
(`src/clusters`).

## Ajouter un cluster

Un cluster est un **compte Kubernetes dans Fournisseurs** (Fournisseurs → Kubernetes) : le même
compte permet de parcourir le cluster ici et fait tourner les moteurs helm et kustomize. L'ajout,
la modification et la suppression s'y font, avec `cloud-accounts:write`. Il faut trois
valeurs, jamais un kubeconfig, car les plugins exec et auth-provider du kubeconfig exécutent
des commandes :

| Champ | Ce que c'est |
|-------|------------|
| Serveur d'API | `https://host[:port]`, sans chemin |
| Certificat CA | PEM, de 1 à 5 certificats. Le serveur doit s'y rattacher ; les CA du système ne sont pas utilisées. |
| Token | Bearer token d'un service account. Il est stocké scellé (`SLD_SECRET_VAULT`) et jamais renvoyé. Modifier le serveur ou la CA demande de saisir à nouveau le token. |

Le RBAC du token décide de ce que kiboUp Cloudstack AI peut faire. Un rôle en lecture seule (`view` plus
`list` sur les secrets pour les releases Helm) suffit pour les onglets de lecture.
Scale, restart, suppression de pod et apply demandent des verbes d'écriture sur ces objets.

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

## Règles réseau (SSRF)

- Le serveur ne doit se résoudre qu'en adresses publiques.
- Un serveur privé (kind, un load balancer interne) doit être listé par l'opérateur
  dans `SLD_KUBE_API_ALLOWLIST` (`host` ou `host:port`, séparés par des virgules).
- L'appel part vers l'adresse qui a été vérifiée, avec un TLS validé contre la CA
  et le nom d'hôte du cluster. Aucune redirection ni aucun proxy n'est suivi.
- Les réponses sont limitées à 16 MiB, et le délai est de 5 s pour se connecter et de 20 s pour lire.

## Permissions

| Permission | Autorise | Accordée par |
|------------|--------|------------|
| `clusters:read` | Tous les onglets ; les logs des pods demandent aussi `cloud-accounts:use` | tous les rôles qui lisent |
| `clusters:operate` | Scale, restart, suppression de pod | `deploy` |
| `clusters:apply` | Appliquer n'importe quel manifeste et exécuter des commandes dans les pods (console), avec les droits du token | aucun rôle système : propriétaires et rôles personnalisés |

Les logs des pods, scale, restart, suppression de pod et apply agissent avec le token du compte ; ils
demandent donc aussi `cloud-accounts:use` (accordé par `deploy`).

Ici, les clusters sont communs à tout le workspace : les liaisons du compte avec les projets et les
environnements choisissent quels deployments l'utilisent, pas qui peut le parcourir. Chaque modification est
écrite dans le journal d'activité.

## Ce qu'elle affiche

- **Des objets de tout type du catalogue.** Le catalogue se trouve dans
  `src/clusters/domain/kinds.py` et `addon_kinds.py`. Un type dont le cluster
  n'a pas la CRD s'affiche « non installé ».
- **Secrets et config maps :** uniquement les noms des clés ; les valeurs ne sortent jamais de l'API.
- **Releases Helm :** lues dans les secrets de release de Helm. Seuls le nom du chart, la version
  et la version de l'application en sont extraits, jamais les values. Une release déployée par kiboUp Cloudstack AI porte
  le label `sld-deployment` et renvoie vers son deployment ; les autres affichent « Hors
  kiboUp Cloudstack AI ». Les charts se déploient depuis une stack, jamais depuis cette page.
- **Utilisation :** lue depuis `metrics.k8s.io`, lorsqu'un metrics server tourne.
- **Add-ons :** détectés par le groupe d'API qu'ils servent ou par la charge de travail qu'ils exécutent
  (`src/clusters/domain/catalog.py`) : autoscaling des nœuds, DNS, certificats, synchronisation
  de secrets, ingress, Gateway API, politiques d'admission, vulnérabilités d'images, coûts,
  métriques et règles d'alerte. L'interface nomme la capacité, pas le produit.

## Déployer des charts et des kustomizations

La vue du cluster ci-dessus sert à regarder et à faire des corrections rapides. Pour garder un chart ou une
kustomization déployés, avec plans, historique et destroy, il faut en faire une stack :

1. Dans **Fournisseurs → Kubernetes**, ajoutez un compte avec les mêmes serveur, CA et
   token, et liez-le au projet et à l'environnement.
2. Créez une stack nommée `k8s_…` avec le moteur `helm` (un dossier contenant `Chart.yaml`) ou
   `kustomize` (un dossier contenant `kustomization.yaml`). L'import d'un dépôt
   détecte les deux et suggère le nom. Une stack helm peut aussi prendre son chart dans un
   dépôt de charts : options du moteur `repository` (https), `chart` (le nom du
   chart) et `version`. Cela demande le container runner, dont le proxy de sortie vérifie
   chaque connexion que fait helm.
3. Déployez-la comme n'importe quelle autre stack. Les variables Helm deviennent des values ; Kustomize n'en prend
   aucune. Les deux savent faire un destroy ; aucun ne détecte le drift.

Le worker écrit son propre kubeconfig à partir du compte (adresse et CA épinglées, aucun
plugin exec). Pour un cluster privé, il lui faut le même `SLD_KUBE_API_ALLOWLIST` que l'API. Options du moteur et limites : `sld-worker/CONTRACT.md`. Exemples :
`examples/localstack/k8s-helm-hello` et `k8s-kustomize-hello`.

## Laboratoire local (kind)

```sh
kind create cluster --name lab
docker network connect kind cloudstack-api-1   # à refaire après avoir recréé l'API
```

Définissez `SLD_KUBE_API_ALLOWLIST=lab-control-plane:6443` dans l'API et dans le worker.

## Console de pod

**Console** sur un pod ouvre le panneau de droite et exécute une commande à la fois dans un
conteneur : sa sortie standard, son erreur standard et son code de sortie reviennent. Il n'y a ni terminal ni
stdin, et aucun shell sauf si vous en écrivez un (`sh -c '…'`) ; une commande s'arrête au bout de 20 s
et la sortie est limitée à 256 KiB. Elle demande `clusters:apply` et `cloud-accounts:use`,
et chaque commande est écrite dans le journal d'activité.
