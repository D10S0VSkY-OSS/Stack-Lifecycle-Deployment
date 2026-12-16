import type { Messages } from "../types";

/** German copy of sign-in and first steps of a new workspace. */
export const auth: Messages["auth"] = {
  title: "Stack Lifecycle Deployment",
  subtitle: "Melde dich mit deinem Konto der Plattform an",
  username: "Benutzername",
  password: "Passwort",
  submit: "Anmelden",
  or: "oder mit deinem Benutzernamen",
  continueWith: "Weiter mit {provider}",
  providers: { google: "Google", entra: "Microsoft" },
  errors: {
    invalid: "Benutzername oder Passwort falsch",
    throttled: "Zu viele Versuche. Warte kurz und versuch es erneut.",
    sso: "Die Anmeldung mit diesem Anbieter ist nicht gelungen. Versuch es noch einmal.",
  },
};

export const onboarding: Messages["onboarding"] = {
  steps: "Schritt {current} von {total}",
  skip: "Vorerst überspringen",
  workspace: {
    title: "Erstell deinen Workspace",
    intro:
      "Ein Workspace fasst deine {terms}, Cloud-Konten und dein Team zusammen. Weitere Personen kannst du später einladen.",
    name: "Name",
    namePlaceholder: "Acme Platform",
    slug: "Kennung",
    slugHint: "Erscheint in den Links: /w/{slug}. Kleinbuchstaben, Ziffern und Bindestriche.",
    create: "Workspace erstellen",
    taken: "Diese Kennung wird schon verwendet. Probier eine andere.",
    failed: "Der Workspace konnte nicht erstellt werden.",
  },
  cloud: {
    title: "Verbinde deine Cloud-Konten",
    intro:
      "Verbinde einen Anbieter, um dort bereitzustellen. Das kannst du jetzt oder später unter Anbieter tun.",
    connect: "Verbinden",
    connectTo: "{name} verbinden",
    connected: "{count, plural, one {# Konto verbunden} other {# Konten verbunden}}",
    start: "Zum Dashboard",
    cards: {
      aws: { name: "AWS", subtitle: "Amazon Web Services" },
      azure: { name: "Azure", subtitle: "Microsoft Azure" },
      gcp: { name: "Google Cloud", subtitle: "Google Cloud Platform" },
      custom: { name: "Benutzerdefiniert", subtitle: "Eigene Variablen für dein IaC-Werkzeug" },
      ssh: { name: "VPS (SSH)", subtitle: "Ein Server über SSH, mit festgelegtem Host-Schlüssel" },
      kubernetes: { name: "Kubernetes", subtitle: "Ein Cluster über seine kubeconfig" },
    },
  },
  projects: {
    deleteNamed: "{name} löschen",
    deleteBody: "Löschen geht nur, wenn nichts es nutzt (Deployments, Scans, Cloud-Konten oder andere Ressourcen).",
    inUse: "Löschen nicht möglich: Es wird noch genutzt (Deployments, Scans, Cloud-Konten oder andere Ressourcen).",
    deleteFailed: "Löschen fehlgeschlagen.",
    intro: "Die {terms} trennen Teams oder Produkte. Gemeinsame Umgebungen gelten für alle {terms}; du kannst auch eine nur für {gender, select, f {eine} other {ein}} {term} anlegen.",
    list: "{Terms} und Umgebungen",
    shared: "Gemeinsam für alle {terms}",
    none: "Noch keine gemeinsamen Umgebungen.",
    empty: "Noch keine {terms}.",
    newProject: "{gender, select, f {Neue} n {Neues} other {Neuer}} {term}",
    newEnvironment: "Neue Umgebung",
    envName: "Name der Umgebung",
    envScope: "Für",
    addEnvironment: "Umgebung hinzufügen",
    envTaken: "Diese Umgebung gibt es dort schon.",
    envFailed: "Die Umgebung konnte nicht angelegt werden.",
  },
  project: {
    title:
      "{gender, select, f {Erstell deine erste} n {Erstell dein erstes} other {Erstell deinen ersten}} {term}",
    intro: "Die {terms} trennen Teams oder Produkte. Umgebungen werden zwischen den {terms} geteilt.",
    name: "Name {gender, select, f {der} n {des} other {des}} {term}",
    namePlaceholder: "Zahlungen",
    environments: "Umgebungen",
    addEnvironment: "Umgebung hinzufügen",
    removeEnvironment: "{name} entfernen",
    existing: "Du hast bereits: {names}",
    create: "{term} erstellen",
    failed:
      "{gender, select, f {Die} n {Das} other {Der}} {term} konnte nicht erstellt werden.",
    finish: "Zum Dashboard",
  },
};
