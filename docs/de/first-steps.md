# Erste Schritte

Von einer leeren Installation bis zum ersten Deployment, in fünf Schritten.

## 1. Den Administrator anlegen

Führe es im API-Container aus. Es fragt nach dem Passwort, und die Plattform verweigert es, sobald ein Administrator existiert.

```sh
docker compose exec api python first_admin.py                              # Docker Compose
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py   # Kubernetes
```

Melde dich als `admin` an.

## 2. Einen Workspace anlegen

Das Portal fragt beim ersten Mal danach. Ein Workspace enthält Projekte, und jedes Projekt hat Umgebungen, etwa `dev` und `prod`.

## 3. Ein Konto verbinden

Füge unter **Anbieter** ein AWS-, Google-Cloud-, Azure-, Kubernetes-, SSH- oder vSphere-Konto hinzu und binde es an eine Umgebung. Seine Secrets werden vor dem Speichern verschlüsselt, und die API gibt sie nie zurück.

## 4. Einen Stack hinzufügen

Ein Stack ist ein Ordner in einem Git-Repository. Gib unter **Stacks** das Repository, den Branch, den Ordner und die Engine an. Der Name beginnt mit dem Anbieter: `aws_`, `gcp_`, `azure_`, `k8s_`, `vps_`, `vsphere_` oder `custom_`.

Ein Terraform-Ordner braucht eine `variables.tf`: Das Deployment-Formular wird daraus erzeugt.

## 5. Deployen

Wähle unter **Deployments** den Stack, das Projekt und die Umgebung, fülle das Formular aus und starte einen Plan. Prüfe ihn und wende ihn dann an. Das Log läuft live, und **Destroy** entfernt, was erstellt wurde.

Für jede Engine gibt es Beispiel-Stacks in [`examples/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/examples/localstack).
