# Erste Schritte

Von einer leeren Installation bis zum ersten Deployment, in fünf Schritten.

## 1. Den Administrator anlegen

Öffne das Portal. Bei einer neuen Installation fordert es dich auf, den Administrator anzulegen, dem alles gehört. Danach führt dich eine Anleitung in fünf Schritten zum ersten Deployment. Die Seite schließt sich endgültig, sobald ein Benutzer existiert.

Ohne Browser führst du es im API-Container aus. Es fragt nach dem Passwort und legt `admin` an.

```sh
docker compose exec api python first_admin.py                              # Docker Compose
kubectl -n cloudstack exec -it deploy/cloudstack-api -- python first_admin.py   # Kubernetes
```

Läuft die Installation nicht auf `localhost`, fragt die Seite zusätzlich nach einem Code, damit dir niemand zuvorkommt. Frag ihn auf dem Server ab:

```sh
docker compose exec api python -m src.identity.infrastructure.setup_code
```

Ohne Zugang zum Container leitest du ihn aus dem Geheimnis der Installation ab:

```sh
printf first-administrator | openssl dgst -sha256 -hmac "$SLD_SECRET_KEY" -r | cut -c1-20
```

## 2. Benenne dein Projekt

Die Anleitung fragt danach: Ein Projekt fasst deine Deployments zusammen und hat Umgebungen wie `dev` und `prod`. Danach kannst du Git verbinden, das ist optional: Ein öffentliches Repository braucht nichts. Die folgenden Abschnitte sind dieselben Schritte, ohne die Anleitung.

## 3. Ein Konto verbinden

Füge unter **Anbieter** ein AWS-, Google-Cloud-, Azure-, Kubernetes-, SSH- oder vSphere-Konto hinzu und binde es an eine Umgebung. Seine Secrets werden vor dem Speichern verschlüsselt, und die API gibt sie nie zurück.

## 4. Einen Stack hinzufügen

Ein Stack ist ein Ordner in einem Git-Repository. Gib unter **Stacks** das Repository, den Branch, den Ordner und die Engine an. Der Name beginnt mit dem Anbieter: `aws_`, `gcp_`, `azure_`, `k8s_`, `vps_`, `vsphere_` oder `custom_`.

Ein Terraform-Ordner braucht eine `variables.tf`: Das Deployment-Formular wird daraus erzeugt.

## 5. Deployen

Wähle unter **Deployments** den Stack, das Projekt und die Umgebung, fülle das Formular aus und starte einen Plan. Prüfe ihn und wende ihn dann an. Das Log läuft live, und **Destroy** entfernt, was erstellt wurde.

Für jede Engine gibt es Beispiel-Stacks in [`examples/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/examples/localstack).
