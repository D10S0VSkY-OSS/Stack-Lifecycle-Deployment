import { pathKey } from "@/lib/path-id";
import { sld } from "@/lib/sld";

export interface Cluster {
  id: string;
  name: string;
  server: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface ClusterInfo {
  version: string | null;
  platform: string | null;
  nodes: number;
  namespaces: string[];
}

export type FieldValue = string | number | boolean | null | string[] | Record<string, unknown>;

export interface ResourceRow {
  name: string;
  namespace: string | null;
  created: string | null;
  fields: Record<string, FieldValue>;
}

export interface ResourceList {
  kind: string;
  installed: boolean;
  items: ResourceRow[];
  truncated: boolean;
}

export interface Addon {
  key: string;
  capability: string;
  installed: boolean;
  kinds: string[];
}

export interface HelmRelease {
  name: string;
  namespace: string;
  revision: number;
  status: string | null;
  chart: string | null;
  app_version: string | null;
  updated: string | null;
  /** The SLD deployment that released it; null when it came from outside SLD. */
  deployment: string | null;
}

export interface UsageRow {
  name: string;
  namespace: string | null;
  cpu: string | null;
  memory: string | null;
}

export interface Usage {
  available: boolean;
  nodes: UsageRow[];
  pods: UsageRow[];
}

export type ExecResult = { stdout: string; stderr: string; exit_code: number | null; truncated: boolean };

export interface ApplyResult {
  dry_run: boolean;
  objects: { kind: string; name: string; namespace: string | null }[];
}

const query = (values: Record<string, string | undefined>) => {
  const params = new URLSearchParams(Object.entries(values).filter((e): e is [string, string] => Boolean(e[1])));
  const text = params.toString();
  return text ? `?${text}` : "";
};

/** Clusters of `ws`: its Kubernetes accounts (clusters:read; changes need :operate). */
export function clustersApi(ws: string) {
  const base = () => `/api/v2/workspaces/${pathKey(ws)}/clusters`;
  const one = (id: string) => `${base()}/${pathKey(id)}`;
  const inside = (id: string, ns: string, kind: string, name: string) =>
    `${one(id)}/namespaces/${pathKey(ns)}/${pathKey(kind)}/${pathKey(name)}`;
  return {
    list: () => sld<Cluster[]>(base()),
    info: (id: string) => sld<ClusterInfo>(`${one(id)}/info`),
    resources: (id: string, kind: string, namespace?: string) =>
      sld<ResourceList>(`${one(id)}/resources/${pathKey(kind)}${query({ namespace })}`),
    addons: (id: string) => sld<Addon[]>(`${one(id)}/addons`),
    helm: (id: string, namespace?: string) => sld<HelmRelease[]>(`${one(id)}/helm-releases${query({ namespace })}`),
    usage: (id: string, namespace?: string) => sld<Usage>(`${one(id)}/usage${query({ namespace })}`),
    logs: (id: string, ns: string, pod: string, container?: string, previous = false) =>
      sld<{ text: string; truncated: boolean }>(
        `${inside(id, ns, "pods", pod)}/logs${query({ container, previous: previous ? "true" : undefined })}`,
      ),
    scale: (id: string, ns: string, kind: string, name: string, replicas: number) =>
      sld(`${inside(id, ns, kind, name)}/scale`, { method: "POST", body: JSON.stringify({ replicas }) }),
    restart: (id: string, ns: string, kind: string, name: string) =>
      sld(`${inside(id, ns, kind, name)}/restart`, { method: "POST" }),
    deletePod: (id: string, ns: string, pod: string) =>
      sld(`${one(id)}/namespaces/${pathKey(ns)}/pods/${pathKey(pod)}`, { method: "DELETE" }),
    exec: (id: string, ns: string, pod: string, command: string, container?: string) =>
      sld<ExecResult>(`${one(id)}/namespaces/${pathKey(ns)}/pods/${pathKey(pod)}/exec`, {
        method: "POST",
        body: JSON.stringify({ command, ...(container ? { container } : {}) }),
      }),
    apply: (id: string, manifest: string, dryRun: boolean) =>
      sld<ApplyResult>(`${one(id)}/apply`, { method: "POST", body: JSON.stringify({ manifest, dry_run: dryRun }) }),
  };
}
