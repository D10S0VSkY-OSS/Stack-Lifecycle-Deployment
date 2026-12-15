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
    other: "Other",
  },
  tabs: "Providers",
  all: "All",
  tabCount: "{name}: {count, plural, one {# deployment} other {# deployments}}",
  more: "Show all providers",
  less: "Hide empty providers",
  engineFilter: "Engine",
  allEngines: "All engines",
  view: {
    label: "Deployments view",
    unified: "All together",
    per_provider: "Per provider",
    useWorkspace: "Use the workspace setting",
    mine: "Your view (only for you)",
    failed: "Could not save the view.",
  },
  settings: {
    title: "Deployments view",
    intro: "How members see the board, the list and the summary: all together, or one tab per provider. Each person can change their own.",
    unifiedHelp: "A single list with all deployments.",
    perProviderHelp: "Tabs for AWS, Google Cloud, Azure, VPS, Kubernetes and Other, with their counts.",
    save: "Save view",
    saved: "Saved.",
    failed: "Could not save. Only owners and administrators can change it.",
  },
};
