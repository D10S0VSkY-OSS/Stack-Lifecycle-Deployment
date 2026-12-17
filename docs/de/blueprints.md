# Blueprints

Ein Blueprint ist ein Infrastrukturbaustein, der fertig zum Deployen ist: Jemand bereitet ihn einmal vor, und der Rest des Teams füllt ein Formular aus.

## Einen deployen

1. Öffne **Stacks → Blueprints** und suche, oder öffne **Filter**: Herkunft, Anbieter und Engine.
2. Wähle eine Karte und drücke **Bereitstellen**. Ihr Formular öffnet sich.
3. Wähle Projekt und Umgebung, fülle das Formular aus und starte einen Plan. Prüfe ihn und wende ihn an.

## Was du siehst

| Herkunft | Was sie enthält |
| --- | --- |
| Neue Anwendung | Eine Startanwendung: Sie erstellt ihr Repository, ihre Infrastruktur und ihr automatisches Deployment |
| Von deinem Team | Die Stacks des Workspace, die du sehen darfst |
| Von der Plattform | Blueprints, die mit der Plattform kommen. Wählst du einen, wird er zu deinen Stacks hinzugefügt, offen für alle Projekte |
| Workflow | [Workflows](workflows.md), deren Schritte schon verbunden sind |

Für die von der Plattform brauchst du die Berechtigung, Stacks hinzuzufügen und zu deployen.

## Blueprints, die mit der Plattform kommen

| Blueprint | Was er erstellt |
| --- | --- |
| `aws_private_bucket` | Einen privaten, verschlüsselten S3-Bucket mit Versionen |
| `aws_static_site` | Einen privaten S3-Bucket hinter CloudFront, über HTTPS |
| `azure_storage` | Ein Speicherkonto mit einem privaten Container, geschlossen außer für die Adressen, die du angibst |
| `gcp_web_service` | Einen Container auf Cloud Run, privat, sofern du nichts anderes angibst |
| `k8s_web_app` | Ein Deployment und einen Service |

Sie erstellen Ressourcen in deinem Konto, die dein Anbieter berechnet. Ihr Code liegt in [`blueprints/`](https://github.com/D10S0VSkY-OSS/Stack-Lifecycle-Deployment/tree/master/blueprints): Um einen zu ändern, kopiere den Ordner in ein eigenes Repository und füge ihn als Stack hinzu. Die Plattform muss github.com erreichen, um sie zu lesen.

## Eine Anwendung erstellen

Vier zum Starten: eine Next.js-Website, eine API in Python, eine API in Node und statische Seiten. Heute gehen sie zu GitHub und Google Cloud Run.

1. Füge unter **Integrationen** ein GitHub-Token hinzu. Ein klassisches braucht die Scopes `repo` und `workflow`; ein fein abgestuftes Schreibzugriff auf Administration, Contents und Workflows.
2. Wähle die Anwendung, drücke **Anwendung erstellen** und gib ihr einen Namen. Die Plattform erstellt ein privates Repository mit dem Code in `app/` und dem Terraform in `infra/` und fügt `infra/` als Stack `gcp-<name>` hinzu.
3. Stelle diesen Stack bereit. Der Dienst antwortet mit einer Beispielseite.
4. Kopiere die Ausgabe `google_cloud` des Deployments. Lege damit in GitHub die Actions-**Variable** `GOOGLE_CLOUD` an. Sie ist kein Geheimnis.
5. Starte den Workflow **Deploy**. Danach stellt jeder Push in `app/` die Anwendung bereit.

GitHub meldet sich bei Google mit eigener Identität an, nur aus diesem Repository und seinem Hauptbranch: Kein Schlüssel wird gespeichert. Der Dienst ist privat, bis du `public` einschaltest.

- Du brauchst die Rechte, Stacks hinzuzufügen und Integrationen zu sehen.
- Das Google-Cloud-Konto muss APIs aktivieren und Cloud Run, Artifact Registry, Dienstkonten und Identitätspools verwalten dürfen.
- Das Token geht auch bei jedem Deployment, das ein Repository dieses Servers klont, an den Worker. Nimm eines nur für die Plattform, begrenzt auf die Organisation, in der sie erstellt.
- Scheitert etwas mittendrin, wird das Repository nicht gelöscht: Die Meldung nennt seine Adresse und den Schritt.

## Eigene veröffentlichen

Jeder Stack ist ein Blueprint. Lege jeden in einen Ordner eines Git-Repositorys und nutze **Aus Git importieren**, um mehrere auf einmal zu registrieren. Damit er leicht zu wählen und auszufüllen ist:

- Schreibe eine Beschreibung und wähle Symbol und Tags: Die Suche liest sie.
- Ordne auf der Seite des Stacks sein Formular: Abschnitte, Beschriftungen, Hilfe, Wertelisten und Standardwerte.
- Wähle, welche Projekte ihn nutzen dürfen.
