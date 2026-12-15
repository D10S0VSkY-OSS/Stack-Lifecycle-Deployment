# Sicherheit und Backups

Was die Plattform schützt, was sie dir überlässt und die zwei Dinge, die du nie verlieren darfst.

## Sichere diese beiden

1. **`SLD_SECRET_VAULT`.** Ohne ihn lassen sich die gespeicherten Cloud-Zugangsdaten nicht lesen, auch nicht aus einem Backup der Datenbank.
2. **Die Terraform-States.** Sie sind die Verbindung zwischen der Plattform und dem, was sie deployt hat. Nutze einen Bucket mit Versionierung oder kopiere das Volume.

Sichere danach Postgres, wie du jede Datenbank sichern würdest.

## Wer die Cloud-Zugangsdaten lesen kann

Jobs laufen im Worker, der den Vault-Key besitzt. Terraform führt den Code des Stacks aus, daher kann **jeder, der einen von ihm selbst geschriebenen Stack deployen darf, die Zugangsdaten lesen, die der Worker öffnen kann**. Das passt für ein Team, das seinen Mitgliedern vertraut, und nicht für Fremde.

Für stärkere Isolation kann der Worker jeden Job in einem eigenen Container ausführen, ohne den Vault-Key und mit einem gefilterten Netzwerk (`SLD_JOB_RUNNER=container`). Dafür braucht er Zugriff auf einen Docker-Daemon. [`play-with-sld/docker`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/play-with-sld/docker) enthält den dazugehörigen Egress-Proxy. Mit `SLD_SAAS_MODE=true` weigert sich die Plattform, Jobs im Worker auszuführen.

## Was schon geschlossen ist

- Nur das Portal ist veröffentlicht. Die API, die Datenbank und die Queue bleiben im internen Netzwerk.
- Der Browser hält nie einen API-Token: Das Portal bewahrt ihn in einem Cookie auf, das Skripte nicht lesen können.
- Zugangsdaten sind nur schreibbar. Die API speichert sie verschlüsselt und gibt sie nie zurück.
- Jeder Job erhält einen Token für seinen eigenen State, der abläuft.
- Verbindungen zu privaten Adressen werden abgelehnt, es sei denn, du [listest sie auf](configuration.md#auf-private-server-zugreifen).
- Die Container der Plattform laufen ohne Root.

## Row-Level Security

Postgres kann die Trennung zwischen Workspaces ebenfalls durchsetzen. Lege eine zweite Rolle an, die die Tabellen nicht besitzt, nutze sie als normalen Benutzer und gib die Adresse des Eigentümers in `SLD_DB_OWNER_URL` an. Die API richtet die Richtlinien beim Start ein.

## Eine Schwachstelle melden

Nutze das [private Melden](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/security/advisories/new) auf GitHub, kein öffentliches Issue.
