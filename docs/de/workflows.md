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

Ein Lauf geht zum nächsten Schritt weiter, wenn etwas ihn dazu auffordert. Die Seite **Workflows** tut das, solange sie geöffnet ist. Hat niemand die Seite offen, wird der laufende Schritt beendet und der nächste wartet, auch bei Wartezeiten, bis jemand sie öffnet oder ein Skript `advances` aufruft.

## Über die API

| Aufruf | Unter `/api/v2/workspaces/{ws}` |
| --- | --- |
| Erstellen oder auflisten | `POST`, `GET /workflows` |
| Einen Lauf starten | `POST /workflows/{id}/runs` |
| Einen Lauf und seine Schritte lesen | `GET /workflow-runs/{id}` |
| Den Lauf zu seinem nächsten Schritt bewegen; rufe es alle paar Sekunden auf | `POST /workflow-runs/{id}/advances` |
| Einen Schritt freigeben oder ablehnen | `POST /workflow-runs/{id}/nodes/{key}/approvals`, `/rejections` |
| Einen Schritt wiederholen | `POST /workflow-runs/{id}/nodes/{key}/retries` |
| Abbrechen | `POST /workflow-runs/{id}/cancellation` |
