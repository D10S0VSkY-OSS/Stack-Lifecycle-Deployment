export const runtime = "nodejs";

import { crossSiteRefused, isCrossSite } from "@/lib/server/bff";
import { signIn } from "@/lib/server/sign-in";

const API_BASE_URL = process.env.API_BASE_URL;
const CLOSED = { needed: false, code_required: false };

/** Whether this install still has no user (public: nobody can sign in yet). */
export async function GET(): Promise<Response> {
  if (!API_BASE_URL) return Response.json(CLOSED);
  const upstream = await fetch(`${API_BASE_URL}/api/v2/setup`, { cache: "no-store" }).catch(() => null);
  return Response.json(upstream?.ok ? await upstream.json() : CLOSED);
}

/** Creates the first administrator and signs them in, on to the first steps. */
export async function POST(request: Request): Promise<Response> {
  if (isCrossSite(request)) return crossSiteRefused();
  if (!API_BASE_URL) return Response.json({ error: "api_base_url_missing" }, { status: 502 });
  const { username, password, code } = (await request.json()) as Record<string, string | undefined>;
  if (!username || !password) return Response.json({ error: "missing_credentials" }, { status: 400 });
  const created = await fetch(`${API_BASE_URL}/api/v2/setup`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ username, password, code: code || null }),
  });
  if (!created.ok) return Response.json({ error: "refused" }, { status: created.status });
  return signIn(API_BASE_URL, username, password, "/onboarding/start");
}
