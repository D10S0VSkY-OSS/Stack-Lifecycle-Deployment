import { newIdempotencyKey } from "@/features/deployments/lib/runs-api";
import { projectSlugs, slugOf } from "@/features/workspaces/lib/project-slugs";
import { pathId, pathKey } from "@/lib/path-id";
import { sld, sldAll } from "@/lib/sld";
import type { ScanResult } from "../types";

/** A scan as /api/v2 answers it (ScanOut). */
export interface ScanV2 extends Omit<ScanResult, "id" | "squad"> {
  id: string;
  project_id: string | null;
  project: string;
  created_at: string | null;
}

/** The v2 answer in the shape the scan screens read; `squad` is the project's slug. */
export const toScan = ({ id, project_id, project, ...rest }: ScanV2, slugs = new Map<string, string>()): ScanResult => ({
  ...rest,
  id: Number(id),
  squad: slugOf(slugs, project_id, project),
});

/** Security scans of workspace `ws` (/api/v2); starting one sends a new key per click. */
export function scansApi(ws: string) {
  const base = () => `/api/v2/workspaces/${pathKey(ws)}`;
  const keyed = (body: unknown): RequestInit => ({
    method: "POST",
    headers: { "Idempotency-Key": newIdempotencyKey() },
    body: JSON.stringify(body),
  });
  return {
    /** Severity counts only: the findings come with one scan. */
    listPath: () => `${base()}/scans?brief=true`,
    list: async (max = 500) => {
      const [rows, slugs] = await Promise.all([sldAll<ScanV2>(`${base()}/scans?brief=true`, 200, max), projectSlugs(ws)]);
      return rows.map((row) => toScan(row, slugs));
    },
    get: async (id: string | number) => toScan(await sld<ScanV2>(`${base()}/scans/${pathId(String(id))}`)),
    remove: (id: string | number) => sld(`${base()}/scans/${pathId(String(id))}`, { method: "DELETE" }),
    /** An account scan of one binding of a cloud account (its v1 id). */
    scanAccount: (provider: string, bindingId: number) =>
      sld<ScanV2>(`${base()}/scans`, keyed({ provider, binding_id: bindingId })),
    scanStack: (stackId: number) => sld<ScanV2>(`${base()}/stacks/${pathId(String(stackId))}/scans`, keyed({})),
  };
}
