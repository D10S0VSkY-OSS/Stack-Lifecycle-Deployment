export const runtime = "nodejs";

import { cookies } from "next/headers";
import { cookieOptions, SLD_TOKEN_COOKIE, SLD_WORKSPACE_COOKIE, crossSiteRefused, isCrossSite } from "@/lib/server/bff";
import { startSession } from "@/lib/server/session";

const API_BASE_URL = process.env.API_BASE_URL;
/** Signed by the API after a sign-in: this device is limited on its own budget. */
const DEVICE_COOKIE = "sld_device";
const DEVICE_HEADER = "x-device-token";
const DEVICE_SECONDS = 90 * 24 * 3600;

/**
 * Password sign-in: trades username and password for the API's JWT and keeps it in an
 * httpOnly cookie (BFF: the token never reaches browser JS). Answers where to go next.
 */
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
  const jar = await cookies();
  const device = jar.get(DEVICE_COOKIE)?.value;
  const upstream = await fetch(`${API_BASE_URL}/api/v2/auth/token`, {
    method: "POST",
    headers: {
      "content-type": "application/json",
      ...(device ? { [DEVICE_HEADER]: device } : {}),
    },
    body: JSON.stringify({ username, password }),
  });
  if (upstream.status === 429) {
    const retryAfter = upstream.headers.get("retry-after") ?? "60";
    return Response.json(
      { error: "too_many_attempts" },
      { status: 429, headers: { "retry-after": retryAfter } },
    );
  }
  if (!upstream.ok) {
    return Response.json({ error: "invalid_credentials" }, { status: 401 });
  }
  const { access_token } = (await upstream.json()) as { access_token: string };
  const fresh = upstream.headers.get(DEVICE_HEADER);
  if (fresh) jar.set(DEVICE_COOKIE, fresh, cookieOptions(DEVICE_SECONDS));
  return Response.json({ next: await startSession(access_token, returnTo ?? "/") });
}

/** Logout: drops the session and the active workspace. */
export async function DELETE(request: Request): Promise<Response> {
  if (isCrossSite(request)) return crossSiteRefused();
  const jar = await cookies();
  jar.delete(SLD_TOKEN_COOKIE);
  jar.delete(SLD_WORKSPACE_COOKIE);
  return Response.json({ ok: true });
}
