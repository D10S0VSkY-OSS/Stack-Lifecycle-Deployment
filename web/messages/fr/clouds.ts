import type { Messages } from "../types";

/** Provider tabs, the deployments view and the engine filter. */
export const clouds: Messages["clouds"] = {
  names: {
    aws: "AWS",
    gcp: "Google Cloud",
    azure: "Azure",
    vps: "VPS",
    kubernetes: "Kubernetes",
    vsphere: "VMware vSphere",
    other: "Autres",
  },
  tabs: "Fournisseurs",
  all: "Tous",
  tabCount: "{name} : {count, plural, one {# deployment} other {# deployments}}",
  more: "Afficher tous les fournisseurs",
  less: "Masquer les fournisseurs vides",
  engineFilter: "Moteur",
  allEngines: "Tous les moteurs",
  view: {
    label: "Vue des déploiements",
    unified: "Tout ensemble",
    per_provider: "Par fournisseur",
    useWorkspace: "Utiliser celle du workspace",
    mine: "Votre vue (visible par vous seul)",
    failed: "Impossible d'enregistrer la vue.",
  },
  settings: {
    title: "Vue des déploiements",
    intro:
      "Comment les membres voient le tableau, la liste et le résumé : tout ensemble ou un onglet par fournisseur. Chacun peut modifier la sienne.",
    unifiedHelp: "Une seule liste avec tous les déploiements.",
    perProviderHelp: "Onglets AWS, Google Cloud, Azure, VPS, Kubernetes et Autres, avec leur nombre.",
    save: "Enregistrer la vue",
    saved: "Enregistré.",
    failed:
      "Impossible d'enregistrer. Seuls les propriétaires et les administrateurs peuvent la modifier.",
  },
};
