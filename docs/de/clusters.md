# Kubernetes-Cluster

Die Seite **Kubernetes** zeigt, was in den Clustern eines Workspace läuft, und erlaubt ein paar
Änderungen: skalieren, Rolling Restart, einen Pod löschen und Server-side Apply. Pod-Logs öffnen sich im
Logs-Panel auf der rechten Seite, genau wie Deployment-Logs. Die API ruft den Cluster direkt auf
(`src/clusters`).

## Einen Cluster hinzufügen

Ein Cluster ist ein **Kubernetes-Konto unter Anbieter** (Anbieter → Kubernetes): Dasselbe
Konto durchsucht hier den Cluster und führt die Engines helm und kustomize aus. Hinzufügen,
Ändern und Entfernen geschehen dort, mit `cloud-accounts:write`. Es sind drei
Werte, nie eine kubeconfig, weil exec- und auth-provider-Plugins in der kubeconfig Befehle
ausführen:

| Feld | Was es ist |
|-------|------------|
| API-Server | `https://host[:port]`, ohne Pfad |
| CA-Zertifikat | PEM, 1 bis 5 Zertifikate. Der Server muss darauf aufbauen; die System-CAs werden nicht verwendet. |
| Token | Bearer-Token eines Service Accounts. Er wird versiegelt gespeichert (`SLD_SECRET_VAULT`) und nie zurückgegeben. Wer den Server oder die CA ändert, braucht den Token erneut. |

Das RBAC des Tokens bestimmt, was kiboUp Cloudstack AI tun kann. Eine Rolle mit reinem Lesezugriff (`view` plus
`list` auf Secrets für Helm-Releases) genügt für die lesenden Tabs. Skalieren, Neustart,
Pod löschen und Apply brauchen Schreib-Verben auf diesen Objekten.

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

## Netzwerkregeln (SSRF)

- Der Server darf nur auf öffentliche Adressen auflösen.
- Ein privater Server (kind, ein interner Load Balancer) muss vom Betreiber
  in `SLD_KUBE_API_ALLOWLIST` eingetragen werden (`host` oder `host:port`, kommagetrennt).
- Der Aufruf geht an die geprüfte Adresse, mit TLS-Prüfung gegen die CA und den Hostnamen
  des Clusters. Weder Redirects noch Proxys werden befolgt.
- Antworten sind auf 16 MiB begrenzt, und das Timeout beträgt 5 s zum Verbinden und 20 s zum Lesen.

## Berechtigungen

| Berechtigung | Erlaubt | Vergeben von |
|------------|--------|------------|
| `clusters:read` | Alle Tabs; Pod-Logs brauchen zusätzlich `cloud-accounts:use` | jeder Rolle, die liest |
| `clusters:operate` | Skalieren, Neustart, Pod löschen | `deploy` |
| `clusters:apply` | Beliebige Manifeste anwenden und Befehle in Pods ausführen (Konsole), mit den Rechten des Tokens | keiner Systemrolle: Eigentümern und eigenen Rollen |

Pod-Logs, Skalieren, Neustart, Pod löschen und Apply handeln mit dem Token des Kontos und
brauchen daher auch `cloud-accounts:use` (vergeben von `deploy`).

Cluster gelten hier workspaceweit: Die Bindungen des Kontos an Projekt und Umgebung
bestimmen, welche Deployments es nutzen, nicht, wer es durchsuchen darf. Jede Änderung wird
im Aktivitätslog festgehalten.

## Was angezeigt wird

- **Objekte jeder Art im Katalog.** Der Katalog liegt in
  `src/clusters/domain/kinds.py` und `addon_kinds.py`. Eine Art, deren CRD im Cluster
  fehlt, wird als „Nicht installiert“ angezeigt.
- **Secrets und Config Maps:** nur Schlüsselnamen; Werte verlassen die API nie.
- **Helm-Releases:** aus den Release-Secrets von Helm gelesen. Nur Chart-Name, Version
  und App-Version kommen daraus, nie die Values. Ein Release, das kiboUp Cloudstack AI deployt hat, trägt
  das Label `sld-deployment` und verlinkt auf sein Deployment; die übrigen heißen „Außerhalb
  von kiboUp Cloudstack AI“. Charts werden aus einem Stack deployt, nie von dieser Seite.
- **Auslastung:** aus `metrics.k8s.io` gelesen, wenn ein Metrics-Server läuft.
- **Add-ons:** erkannt an der API-Gruppe, die sie bereitstellen, oder am Workload, den sie ausführen
  (`src/clusters/domain/catalog.py`): Node-Autoscaling, DNS, Zertifikate, Secret-
  Sync, Ingress, Gateway API, Admission-Richtlinien, Image-Schwachstellen, Kosten,
  Metriken und Alert-Regeln. Die UI nennt die Fähigkeit, nicht das Produkt.

## Charts und Kustomizations deployen

Die Cluster-Ansicht oben dient zum Ansehen und für schnelle Korrekturen. Damit ein Chart oder eine
Kustomization dauerhaft deployt bleibt, mit Plänen, Verlauf und Destroy, wird daraus ein Stack:

1. Füge unter **Anbieter → Kubernetes** ein Konto mit demselben Server, derselben CA und
   demselben Token hinzu und binde es an das Projekt und die Umgebung.
2. Erstelle einen Stack namens `k8s_…` mit der Engine `helm` (ein Ordner mit `Chart.yaml`) oder
   `kustomize` (ein Ordner mit `kustomization.yaml`). Beim Import eines Repositorys werden
   beide erkannt und der Name wird vorgeschlagen. Ein helm-Stack kann sein Chart auch aus einem
   Chart-Repository beziehen: Engine-Optionen `repository` (https), `chart` (der Name
   des Charts) und `version`. Das braucht den Container Runner, dessen Egress-Proxy
   jede Verbindung von helm prüft.
3. Deploye ihn wie jeden anderen Stack. Helm-Variablen werden zu Values; Kustomize nimmt
   keine. Beide unterstützen Destroy; keine erkennt Drift.

Der Worker schreibt aus dem Konto seine eigene kubeconfig (festgelegte Adresse und CA, keine
exec-Plugins). Für einen privaten Cluster braucht er dieselbe `SLD_KUBE_API_ALLOWLIST` wie die API.
Engine-Optionen und Limits: `sld-worker/CONTRACT.md`. Beispiele:
`examples/localstack/k8s-helm-hello` und `k8s-kustomize-hello`.

## Lokales Lab (kind)

```sh
kind create cluster --name lab
docker network connect kind cloudstack-api-1   # nach dem Neuanlegen der API erneut
```

Setze `SLD_KUBE_API_ALLOWLIST=lab-control-plane:6443` in der API und im Worker.

## Pod-Konsole

**Konsole** an einem Pod öffnet das Panel auf der rechten Seite und führt jeweils einen Befehl in einem
Container aus: Stdout, Stderr und Exit-Code kommen zurück. Es gibt kein Terminal und kein
Stdin, und keine Shell, es sei denn, du schreibst eine (`sh -c '…'`); ein Befehl wird nach 20 s abgebrochen,
und die Ausgabe ist auf 256 KiB begrenzt. Es braucht `clusters:apply` und `cloud-accounts:use`,
und jeder Befehl wird im Aktivitätslog festgehalten.
