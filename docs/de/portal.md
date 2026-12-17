# Rund um das Portal

Wofür jeder Bereich da ist und wer ihn nutzen kann.

| Bereich | Was du dort tust |
| --- | --- |
| Deployments | Plan, Apply, Destroy und Drift prüfen. Jedes behält sein Log, die geschätzten Kosten und seinen Verlauf. |
| Stacks | Die Git-Ordner registrieren, die deployt werden können, und festlegen, welche Projekte sie nutzen dürfen. |
| [Blueprints](blueprints.md) | Eine fertige Vorlage wählen, ihr Formular ausfüllen und sie deployen. |
| [Workflows](workflows.md) | Mehrere Stacks der Reihe nach deployen, mit Freigaben. |
| Zeitpläne | Ein Deployment, eine Drift-Prüfung, eine Richtlinie oder einen Scan nach Zeitplan ausführen. |
| Anbieter | Cloud-Konten, Cluster und Server verbinden. |
| [Kubernetes](clusters.md) | Ansehen und verwalten, was in Kubernetes läuft. |
| Integrationen | Die Tokens von GitHub, GitLab, Jira und anderen aufbewahren. Private Repositories nutzen sie. |
| Scans (Pro) | Den Code deiner Stacks und die Posture deiner Cloud-Konten prüfen, einmal oder täglich. Ein Befund mit bekannter Lösung führt zu seiner Regel. |
| Governance (Pro) | Ein Konto mit fertigen Regeln überwachen, für Sicherheit oder Kosten. Sie melden nur, bis du dich fürs Beheben entscheidest, und zum Löschen musst du den Kontonamen eingeben. Beheben braucht eine Rolle, die das erlaubt. |
| FinOps | Budgets mit den Ausgaben vergleichen und Einsparungen prüfen. |

## Rollen

Eine Rolle gilt dort, wo du sie vergibst: in einem Workspace, einem Projekt oder einer Umgebung.

| Rolle | Darf |
| --- | --- |
| Eigentümer | Alles im Workspace |
| Administrator | Stacks, Deployments, Mitglieder und Integrationen verwalten |
| Entwicklung | Deployen und lesen |
| Dienstkonto | Deployen und lesen, für Skripte und API-Keys |
| FinOps | Budgets und Kosten verwalten und lesen |
| Auditor | Nur lesen |
| Leser | Nur lesen, dort, wo sie vergeben ist |

Eigene Rollen kannst du unter **Rollen** anlegen.

## Export als CSV

Der [Terminal-Client](api.md#terminal-client) schreibt Deployments, Stacks, Tasks, Aktivität oder Benutzer in eine Datei, nur mit den Zeilen, die du sehen darfst:

```sh
SLD_TOKEN=... ./sld-cli export deployments deployments.csv
```
