import { engineLook } from "@/features/stacks/lib/engines";
import type { TechLogoName } from "@sld/ui/tech-logos";
import type { TemplateId } from "@/features/workflows/lib/templates";

export type Source = "app" | "team" | "starter" | "workflow";

/** What every card shows: a starter, a stack of the workspace or a workflow template. */
export interface Blueprint {
  source: Source;
  /** Unique in the gallery: the stack's name, or the template's id. */
  name: string;
  title: string;
  description: string;
  href: string;
  iac_type?: string | null;
  tags?: string[] | null;
  icon?: string | null;
  icon_path?: string | null;
  service?: string;
  /** An application: its technology's mark, drawn on its cover. */
  mark?: TechLogoName;
  template?: TemplateId;
}

/** Provider of a stack, from its name's first word (aws_vpc, gcp-bucket), as the API reads it. */
const PROVIDERS: Record<string, string> = {
  aws: "AWS",
  gcp: "Google Cloud",
  azure: "Azure",
  k8s: "Kubernetes",
  vps: "SSH",
  vsphere: "vSphere",
};

export const providerName = (stack: string): string | undefined =>
  PROVIDERS[stack.toLowerCase().split(/[-_]/)[0] ?? ""];

/** What a blueprint answers to each filter; undefined = that filter does not apply to it. */
const FACETS = {
  source: (item: Blueprint) => item.source as string,
  provider: (item: Blueprint) => (item.source === "workflow" ? undefined : providerName(item.mark ? "gcp" : item.name)),
  engine: (item: Blueprint) => (item.source === "workflow" ? undefined : engineLook(item.iac_type).name),
};
export type Facet = keyof typeof FACETS;
export const FACET_IDS = Object.keys(FACETS) as Facet[];
export type Filters = Record<Facet, string[]>;
export const NO_FILTERS: Filters = { source: [], provider: [], engine: [] };

/** The values of a filter that at least one item has, sorted. */
export const facetValues = (items: readonly Blueprint[], facet: Facet) =>
  [...new Set(items.map(FACETS[facet]))].filter((v) => v !== undefined).sort();

export const countFilters = (filters: Filters) => FACET_IDS.reduce((n, id) => n + filters[id].length, 0);

/** Items holding every word of the query and, per filter in use, one of its values. */
export function search(items: readonly Blueprint[], query: string, filters: Filters): Blueprint[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return items.filter((item) => {
    const facets = FACET_IDS.map((id) => [filters[id], FACETS[id](item) ?? ""] as const);
    if (facets.some(([picked, value]) => picked.length && !picked.includes(value))) return false;
    const text = [item.title, item.name, item.description, ...facets.map(([, v]) => v), ...(item.tags ?? [])]
      .join(" ")
      .toLowerCase();
    return words.every((word) => text.includes(word));
  });
}
