import type { Messages } from "../types";

/** German copy of the blueprints gallery. `creates` holds one item per line. */
export const blueprints: Messages["blueprints"] = {
  title: "Blueprints",
  description: "Starte mit fertigen Bausteinen, von der Plattform und von deinem Team.",
  search: "Blueprints suchen",
  filters: "Filter",
  clearFilters: "Filter löschen",
  emptyTitle: "Kein Blueprint passt",
  emptyText: "Versuche einen anderen Text oder lösche die Filter.",
  notFound: "Diesen Blueprint gibt es nicht, oder du darfst ihn nicht sehen.",
  viewCode: "Code ansehen",
  viewStack: "Stack ansehen",
  adding: "Wird hinzugefügt…",
  addFailed: "Konnte nicht hinzugefügt werden. Prüfe, ob die Plattform github.com erreicht.",
  creates: "Was er erstellt",
  bills: "Wird in deinem Konto erstellt und von deinem Anbieter berechnet. Vor dem Anwenden siehst du den Plan.",
  facets: { source: "Herkunft", provider: "Anbieter", engine: "Engine" },
  sources: { app: "Neue Anwendung", team: "Von deinem Team", starter: "Von der Plattform", workflow: "Workflow" },
  appCreates: "Ein privates Repository in deinem GitHub, mit Code, Infrastruktur und automatischem Deployment\nEinen Cloud-Run-Dienst, der ohne Datenverkehr auf null herunterfährt\nEine Registry für seine Images\nDen Zugriff dieses Repositorys auf Google, ohne gespeicherte Schlüssel",
  newApp: {
    notConnected: "Hier ist kein GitHub verbunden. Füge es unter Integrationen hinzu.",
    title: "Eine Anwendung erstellen",
    create: "Anwendung erstellen",
    creating: "Repository wird erstellt…",
    name: "Name",
    nameHelp: "So heißt das Repository. Kleinbuchstaben, Ziffern und Bindestriche; beginnt mit einem Buchstaben.",
    owner: "GitHub-Organisation",
    ownerHelp: "Leer: das Konto des Tokens.",
    project: "{Term}",
    everyProject: "Alle {terms}",
    token: "Nutzt das GitHub-Token deiner Integrationen. Es muss Repositorys und Workflows erstellen dürfen.",
    integrations: "Integrationen ansehen",
  },
  apps: {
    nextjs: { name: "Next.js-Website", text: "Eine React-Website, bereit zum Wachsen." },
    fastapi: { name: "Python-API", text: "Eine API mit FastAPI und ihrer Dokumentation." },
    node_api: { name: "Node-API", text: "Eine kleine API ohne Abhängigkeiten." },
    static_site: { name: "Statische Seiten", text: "HTML, ausgeliefert von nginx." },
  },
  starters: {
    aws_static_site: {
      name: "Statische Website",
      text: "Seiten in einem privaten Bucket, per HTTPS über CloudFront ausgeliefert.",
      creates: "Einen privaten, verschlüsselten S3-Bucket mit einer ersten Seite\nEine CloudFront-Distribution mit HTTPS\nDie Berechtigung, dass nur diese Distribution den Bucket liest",
    },
    gcp_web_service: {
      name: "Webdienst",
      text: "Dein Container auf Cloud Run, der ohne Datenverkehr auf null herunterfährt.",
      creates: "Einen Cloud-Run-Dienst mit dem Image deiner Wahl\nSkalierung von null bis zu deinem Höchstwert\nÖffentlichen Zugriff nur, wenn du ihn einschaltest",
    },
    k8s_web_app: {
      name: "Webanwendung",
      text: "Ein Container mit mehreren Kopien hinter einem Service.",
      creates: "Ein Deployment mit mehreren Kopien, ohne Administratorrechte\nEinen Service im Cluster, auf Port 80",
    },
    aws_private_bucket: {
      name: "Privater Bucket",
      text: "Ein verschlüsselter S3-Bucket mit Versionen und ohne öffentlichen Zugriff.",
      creates: "Einen S3-Bucket mit Verschlüsselung und Versionen\nDie Sperre für jeden öffentlichen Zugriff",
    },
    azure_storage: {
      name: "Speicher",
      text: "Ein geschlossenes Speicherkonto mit einem privaten Container.",
      creates: "Eine Ressourcengruppe\nEin Speicherkonto mit Versionen, nur für die angegebenen Adressen offen\nEinen privaten Container",
    },
  },
};
