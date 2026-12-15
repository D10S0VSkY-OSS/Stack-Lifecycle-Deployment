import type { Messages } from "../types";

/** German copy of the provider tabs, the deployments view and the engine filter. */
export const clouds: Messages["clouds"] = {
  names: {
    aws: "AWS",
    gcp: "Google Cloud",
    azure: "Azure",
    vps: "VPS",
    kubernetes: "Kubernetes",
    vsphere: "VMware vSphere",
    other: "Andere",
  },
  tabs: "Anbieter",
  all: "Alle",
  tabCount: "{name}: {count, plural, one {# Deployment} other {# Deployments}}",
  more: "Alle Anbieter anzeigen",
  less: "Leere Anbieter ausblenden",
  engineFilter: "Engine",
  allEngines: "Alle Engines",
  view: {
    label: "Ansicht der Deployments",
    unified: "Alles zusammen",
    per_provider: "Pro Anbieter",
    useWorkspace: "Die des Workspace verwenden",
    mine: "Deine Ansicht (nur für dich)",
    failed: "Die Ansicht konnte nicht gespeichert werden.",
  },
  settings: {
    title: "Ansicht der Deployments",
    intro:
      "Wie die Mitglieder das Board, die Liste und die Übersicht sehen: alles zusammen oder ein Tab pro Anbieter. Jede Person kann ihre eigene ändern.",
    unifiedHelp: "Eine einzige Liste mit allen Deployments.",
    perProviderHelp: "Tabs für AWS, Google Cloud, Azure, VPS, Kubernetes und Andere, mit Anzahl.",
    save: "Ansicht speichern",
    saved: "Gespeichert.",
    failed:
      "Konnte nicht gespeichert werden. Nur Eigentümer und Administratoren können sie ändern.",
  },
};
