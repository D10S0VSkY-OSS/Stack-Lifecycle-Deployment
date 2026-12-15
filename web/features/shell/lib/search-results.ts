import type { Account } from "@/features/cloud-accounts/lib/api";
import type { WorkflowDef } from "@/features/workflows/types";
import type { Deployment, Stack } from "@/lib/sld";

export const SEARCH_KINDS = ["all", "section", "deployment", "stack", "provider", "workflow"] as const;
export type SearchKind = (typeof SEARCH_KINDS)[number];
type ResultKind = Exclude<SearchKind, "all">;
export type SearchResult = { kind: ResultKind; key: string; title: string; meta: string; href: string };
/** A navigation entry already in the UI language. */
export type Section = { title: string; meta: string; href: string };

export type SearchSources = {
  sections: Section[];
  deployments: Deployment[];
  stacks: Stack[];
  providers: Account[];
  workflows: WorkflowDef[];
};

const details = (...parts: (string | null | undefined)[]) => parts.filter(Boolean).join(" · ");

/** One mapper per kind, in the order results are listed: sections first so they stay in view. */
const MAPPERS: { [K in ResultKind]: (sources: SearchSources) => Omit<SearchResult, "kind" | "key">[] } = {
  section: (s) => s.sections,
  deployment: (s) =>
    s.deployments.map((d) => ({
      title: d.name,
      meta: details(d.stack_name, d.environment, d.squad),
      href: `/deploys/${d.id}`,
    })),
  stack: (s) =>
    s.stacks.map((st) => ({
      title: st.stack_name,
      meta: details(st.iac_type, st.description),
      href: `/stacks/${st.id}`,
    })),
  // shortcut: the providers page has no per-account URL, so every account opens the list.
  provider: (s) =>
    s.providers.map((a) => ({ title: a.name, meta: details(a.provider, a.region), href: "/providers" })),
  workflow: (s) =>
    s.workflows.map((w) => ({
      title: w.name,
      meta: details(w.squad, w.description),
      href: `/workflows/${w.id}`,
    })),
};

/** Every word typed must appear in `text`, in any case. */
export function matchesWords(text: string, query: string) {
  const haystack = text.toLowerCase();
  return query.toLowerCase().split(/\s+/).filter(Boolean).every((word) => haystack.includes(word));
}

/** Everything that matches the query, narrowed to one kind unless `all`. */
export function searchResults(sources: SearchSources, query: string, kind: SearchKind): SearchResult[] {
  const kinds = (Object.keys(MAPPERS) as ResultKind[]).filter((k) => kind === "all" || k === kind);
  return kinds.flatMap((k) =>
    MAPPERS[k](sources)
      .map((r, index) => ({ ...r, kind: k, key: `${k}-${index}` }))
      .filter((r) => matchesWords(`${r.title} ${r.meta}`, query)),
  );
}
