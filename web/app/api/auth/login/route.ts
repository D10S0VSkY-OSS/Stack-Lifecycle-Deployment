export const runtime = "nodejs";

import { cookies } from "next/headers";
import { SLD_TOKEN_COOKIE, SLD_WORKSPACE_COOKIE, crossSiteRefused, isCrossSite } from "@/lib/server/bff";
import { signIn } from "@/lib/server/sign-in";

const API_BASE_URL = process.env.API_BASE_URL;

/** Password sign-in. */
export async function POST(request: Request): Promise<Response> {
  if (isCrossSite(request)) return crossSiteRefused();
  if (!API_BASE_URL) {
    return Response.json({ error: "api_base_url_missing" }, { status: 502 });
  }
  const { username, password, returnTo } = (await request.json()) as {
    username?: string;
    password?: string;
    returnTo?: string;
  };
  if (!username || !password) {
    return Response.json({ error: "missing_credentials" }, { status: 400 });
  }
  return signIn(API_BASE_URL, username, password, returnTo ?? "/");
}

/** Logout: drops the session and the active workspace. */
export async function DELETE(request: Request): Promise<Response> {
  if (isCrossSite(request)) return crossSiteRefused();
  const jar = await cookies();
  jar.delete(SLD_TOKEN_COOKIE);
  jar.delete(SLD_WORKSPACE_COOKIE);
  return Response.json({ ok: true });
}
