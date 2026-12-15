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
    other: "Outros",
  },
  tabs: "Fornecedores",
  all: "Todos",
  tabCount: "{name}: {count, plural, one {# deployment} other {# deployments}}",
  more: "Mostrar todos os fornecedores",
  less: "Ocultar fornecedores vazios",
  engineFilter: "Motor",
  allEngines: "Todos os motores",
  view: {
    label: "Vista dos deployments",
    unified: "Tudo junto",
    per_provider: "Por fornecedor",
    useWorkspace: "Usar a do workspace",
    mine: "A sua vista (só para si)",
    failed: "Não foi possível guardar a vista.",
  },
  settings: {
    title: "Vista dos deployments",
    intro:
      "Como os membros veem o painel, a lista e o resumo: tudo junto ou um separador por fornecedor. Cada pessoa pode alterar a sua.",
    unifiedHelp: "Uma única lista com todos os deployments.",
    perProviderHelp: "Separadores AWS, Google Cloud, Azure, VPS, Kubernetes e Outros, com a respetiva contagem.",
    save: "Guardar vista",
    saved: "Guardado.",
    failed: "Não foi possível guardar. Só os proprietários e administradores a podem alterar.",
  },
};
