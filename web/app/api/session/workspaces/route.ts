export const runtime = "nodejs";

import { cookies } from "next/headers";
import { failure, SLD_WORKSPACE_COOKIE, sessionToken, crossSiteRefused, isCrossSite } from "@/lib/server/bff";
import { activeOf, listWorkspaces, setActiveWorkspace } from "@/lib/server/session";

/** The person's workspaces and the active one (the cookie's, while still a member). */
export async function GET(): Promise<Response> {
  const token = await sessionToken();
  if (!token) return failure(401, "UNAUTHENTICATED");
  const workspaces = await listWorkspaces(token);
  if (!workspaces) return failure(502, "WORKSPACES_UNAVAILABLE");
  const current = activeOf(workspaces, (await cookies()).get(SLD_WORKSPACE_COOKIE)?.value);
  if (current) await setActiveWorkspace(current.slug);
  return Response.json({ current, workspaces });
}

/** Switch: only to a workspace the API lists for this person. */
export async function POST(request: Request): Promise<Response> {
  if (isCrossSite(request)) return crossSiteRefused();
  const token = await sessionToken();
  if (!token) return failure(401, "UNAUTHENTICATED");
  const { slug } = (await request.json().catch(() => ({}))) as { slug?: unknown };
  const workspaces = (await listWorkspaces(token)) ?? [];
  const chosen = workspaces.find((w) => w.slug === slug);
  if (!chosen) return failure(404, "NOT_FOUND");
  await setActiveWorkspace(chosen.slug);
  return Response.json({ current: chosen });
}
