# Workflows

Ein Workflow deployt mehrere Stacks der Reihe nach, mit Freigaben und Bedingungen dazwischen.

## Einen erstellen

Erstelle unter **Workflows** einen und füge Schritte hinzu. Ein Schritt läuft, wenn die Schritte, die er braucht, beendet sind, und Schritte, die nicht voneinander abhängen, laufen gleichzeitig.

| Schritt | Was er tut |
| --- | --- |
| Deployment | Deployt einen Stack in einem Projekt und einer Umgebung |
| Freigabe | Wartet auf eine Person |
| Bedingung | Vergleicht einen Output eines früheren Schritts und öffnet einen Zweig |
| Zusammenführung | Wartet auf mehrere Zweige |
| Wartezeit | Wartet, bis zu sieben Tage |
| Rollback | Zerstört, was ein früherer Schritt deployt hat |
| Auslöser | Markiert, wo der Lauf beginnt |
| Benachrichtigung | Sendet eine Nachricht an deine Integrationen |

## Werte zwischen Schritten weitergeben

Eine Variable kann mit `${step.outputs.name}` einen Output eines früheren Schritts übernehmen, zum Beispiel die Adresse eines Servers, den Terraform für den Ansible-Schritt erstellt hat, der ihn konfiguriert. Siehe [Ansible über SSH](ansible.md).

## Wenn etwas fehlschlägt

- Die Schritte, die von ihm abhängen, laufen nicht, und der Lauf wird als fehlgeschlagen markiert.
- Ein Schritt kann so markiert werden, dass er nur bei einem Fehler läuft, etwa ein Rollback oder eine Nachricht.
- Ein fehlgeschlagener Schritt lässt sich wiederholen, ohne neu zu beginnen.

## Den Lauf in Bewegung halten

Ein Lauf geht von selbst zum nächsten Schritt weiter, innerhalb von etwa 15 Sekunden, oder sofort, solange seine Seite geöffnet ist. Er läuft mit den Berechtigungen der Person weiter, die ihn gestartet hat: Verliert sie diese, hält er dort an. Nach 7 Tagen geht er nur weiter, wenn ihn jemand öffnet.

Beim Update von 4.0.0 laufen Läufe weiter, die warteten, weil niemand die Seite offen hatte. Brich vorher die ab, die du nicht mehr willst.

## Über die API

| Aufruf | Unter `/api/v2/workspaces/{ws}` |
| --- | --- |
| Erstellen oder auflisten | `POST`, `GET /workflows` |
| Einen Lauf starten | `POST /workflows/{id}/runs` |
| Einen Lauf und seine Schritte lesen | `GET /workflow-runs/{id}` |
| Den Lauf jetzt zu seinem nächsten Schritt bewegen | `POST /workflow-runs/{id}/advances` |
| Einen Schritt freigeben oder ablehnen | `POST /workflow-runs/{id}/nodes/{key}/approvals`, `/rejections` |
| Einen Schritt wiederholen | `POST /workflow-runs/{id}/nodes/{key}/retries` |
| Abbrechen | `POST /workflow-runs/{id}/cancellation` |
