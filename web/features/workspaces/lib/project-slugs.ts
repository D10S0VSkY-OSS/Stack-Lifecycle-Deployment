import { pathKey } from "@/lib/path-id";
import { sldAll } from "@/lib/sld";

/** Project id → slug of workspace `ws`. A v2 answer's `project` is the v1 squad, which
 *  can differ from the slug; screens and request bodies name projects by slug. */
export async function projectSlugs(ws: string): Promise<Map<string, string>> {
  const rows = await sldAll<{ id: string; slug: string }>(
    `/api/v2/workspaces/${pathKey(ws)}/projects`,
  );
  return new Map(rows.map((p) => [p.id, p.slug]));
}

/** The slug of `projectId`, or `fallback` (the v1 squad) for a row with no project. */
export const slugOf = (slugs: Map<string, string>, projectId: string | null, fallback: string) =>
  (projectId ? slugs.get(projectId) : undefined) ?? fallback;
