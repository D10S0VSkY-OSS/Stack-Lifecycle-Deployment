export const runtime = "nodejs";

import { cookies } from "next/headers";
import {
  cookieOptions,
  crossSiteRefused,
  isCrossSite,
  localRedirect,
  sessionToken,
  SSO_LINK_COOKIE,
  SSO_PENDING_COOKIE,
} from "@/lib/server/bff";

const PENDING_SECONDS = 600;

/**
 * Link an external account to the signed-in user (a form POST from /account). The API
 * seals the user id of this session into the pending state; the callback links only for
 * the same session, so a forged callback cannot link into someone else's account.
 */
export async function POST(request: Request, { params }: { params: Promise<{ provider: string }> }) {
  if (isCrossSite(request)) return crossSiteRefused();
  const { provider } = await params;
  const base = process.env.API_BASE_URL;
  const token = await sessionToken();
  if (!token) return localRedirect("/auth/login?returnTo=%2Faccount");
  if (!base || !/^[a-z]+$/.test(provider)) return localRedirect("/account?link=error");
  const upstream = await fetch(new URL(`/api/v2/me/sso-identities/${provider}/start`, base), {
    method: "POST",
    headers: { authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (!upstream.ok) return localRedirect("/account?link=error");
  const { authorize_url, pending } = (await upstream.json()) as {
    authorize_url: string;
    pending: string;
  };
  const jar = await cookies();
  jar.delete({ name: SSO_PENDING_COOKIE, path: "/auth/" });
  jar.set(SSO_LINK_COOKIE, pending, { ...cookieOptions(PENDING_SECONDS), path: "/auth/" });
  return Response.redirect(authorize_url, 303);
}
