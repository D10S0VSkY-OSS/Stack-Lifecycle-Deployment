# Upgrade von 3.x

Version 4 ist eine neue Plattform mit derselben Idee. Lies das, bevor du eine Installation anfasst, die in Benutzung ist.

## Aus Stack Lifecycle Deployment wird Cloud Stack

Bis Version 3 hieß das Projekt Stack Lifecycle Deployment, kurz SLD. Seit Version 4 heißt es **Cloud Stack**. Es ist dasselbe Projekt vom selben Autor.

Das Repository behält seine Adresse `Stack-Lifecycle-Deployment`, damit Links und Verweise auf anderen Websites und in anderen Projekten weiter funktionieren. Auch die Images und Einstellungen behalten die Präfixe `sld-` und `SLD_`. Was sich mit Version 4 geändert hat, steht weiter unten.

## Was entfällt

| In 3.x | In 4.0 |
| --- | --- |
| MySQL | Nur PostgreSQL |
| `sld-dashboard` (Flask) | `sld-web` (Next.js) |
| `sld-schedule` | Der Service `schedule`, aus dem API-Image |
| API `/api/v1` | Nur `/api/v2` |
| `sld_cli.py` | `deploy/compose/init.sh` und `sld-cli` |
| Kustomize-Manifeste | Helm-Chart |
| Squads | Projekte, innerhalb eines Workspace |
| Images `latest` | Eine feste Version, etwa `4.0.0`. `latest` bleibt bei 3.x, damit eine alte Installation nicht von selbst auf 4.0 springt. |
| MIT-Lizenz | Apache License 2.0. Releases bis 3.6 bleiben MIT. |

## Der sichere Weg

Installiere 4.0 neben der alten Installation und verschiebe die Stacks einen nach dem anderen:

1. Installiere 4.0 mit einer eigenen Datenbank.
2. Füge die Konten und die Stacks erneut hinzu.
3. Verschiebe für jedes Deployment seinen Terraform-State in die neue Installation und führe einen Plan aus. Er muss melden, dass es nichts zu ändern gibt.
4. Stoppe die alte Installation, wenn jeder Plan sauber ist.

## Die alte Datenbank weiterverwenden

Die API migriert das Schema beim Start: Squads werden zu Projekten eines ersten Workspace, und Rollen werden auf die neuen abgebildet. Dafür braucht es PostgreSQL. Kopiere die Daten also aus MySQL zuerst mit [pgloader](https://pgloader.io/) und führe danach [`postgres-post-migrate.sql`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/blob/master/play-with-sld/migrations/postgres-post-migrate.sql) aus.

> Arbeite an einer Kopie und behalte das alte `SLD_SECRET_VAULT`. Dieser Weg wurde zwischen Entwicklungsversionen genutzt. Von den 3.x-Releases aus wurde er nicht getestet.

Version 4 weigert sich zu starten, wenn Vault- und Secret-Key die sind, die alte Beispiele veröffentlicht haben. Ist das bei dir der Fall, nimm den sicheren Weg.
