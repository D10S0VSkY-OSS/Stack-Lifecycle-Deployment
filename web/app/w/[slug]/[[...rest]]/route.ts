export const runtime = "nodejs";

import { sessionToken, localRedirect } from "@/lib/server/bff";
import { listWorkspaces, setActiveWorkspace } from "@/lib/server/session";

/**
 * `/w/{slug}/…` opens a page in that workspace (a shareable link): it
 * becomes the active one and the page loads at `/…`. Not a member: not found.
 */
export async function GET(
  request: Request,
  { params }: { params: Promise<{ slug: string; rest?: string[] }> },
) {
  const { slug, rest = [] } = await params;
  const token = await sessionToken();
  if (!token) {
    const back = new URL(request.url).pathname;
    return localRedirect(`/auth/login?returnTo=${encodeURIComponent(back)}`);
  }
  const found = ((await listWorkspaces(token)) ?? []).find((w) => w.slug === slug);
  if (!found) return new Response("Not found", { status: 404 });
  await setActiveWorkspace(found.slug);
  const path = `/${rest.map(encodeURIComponent).join("/")}${new URL(request.url).search}`;
  return localRedirect(path);
}
