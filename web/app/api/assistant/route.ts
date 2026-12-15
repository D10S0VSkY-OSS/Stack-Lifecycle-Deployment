import { cookies } from "next/headers";
import { assistantPaths } from "@/features/assistant/endpoints";
import { SLD_WORKSPACE_COOKIE, crossSiteRefused, failure, forward, isCrossSite } from "@/lib/server/bff";

export const runtime = "nodejs";

/**
 * Thin streaming hop: the AG-UI run goes to the API with the session's bearer token and
 * the SSE answer comes back unchanged. The browser never talks to the API directly.
 */
export async function POST(request: Request) {
  if (isCrossSite(request)) return crossSiteRefused();
  const workspace = (await cookies()).get(SLD_WORKSPACE_COOKIE)?.value;
  if (!workspace) return failure(409, "WORKSPACE_REQUIRED");
  return forward(request, assistantPaths(workspace).agui, {
    "content-type": "application/json",
    accept: "text/event-stream",
  });
}
