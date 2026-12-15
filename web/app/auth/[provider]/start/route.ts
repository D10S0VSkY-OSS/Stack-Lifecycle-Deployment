export const runtime = "nodejs";

import { cookies } from "next/headers";
import {
  cookieOptions,
  safeReturnPath,
  SSO_LINK_COOKIE,
  SSO_PENDING_COOKIE,
  localRedirect,
} from "@/lib/server/bff";
const PENDING_SECONDS = 600;

/**
 * SSO step 1-3: the API builds the authorize URL and seals PKCE, state and
 * nonce; the sealed value waits here in an httpOnly cookie for the callback.
 */
export async function GET(request: Request, { params }: { params: Promise<{ provider: string }> }) {
  const { provider } = await params;
  const base = process.env.API_BASE_URL;
  const failed = "/auth/login?error=sso";
  if (!base || !/^[a-z]+$/.test(provider)) return localRedirect(failed);
  const returnTo = safeReturnPath(new URL(request.url).searchParams.get("returnTo"));
  const upstream = await fetch(new URL(`/api/v2/auth/sso/${provider}/start`, base), {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ return_to: returnTo }),
    cache: "no-store",
  });
  if (!upstream.ok) return localRedirect(failed);
  const { authorize_url, pending } = (await upstream.json()) as {
    authorize_url: string;
    pending: string;
  };
  const jar = await cookies();
  jar.delete({ name: SSO_LINK_COOKIE, path: "/auth/" });
  jar.set(SSO_PENDING_COOKIE, pending, {
    ...cookieOptions(PENDING_SECONDS),
    path: "/auth/",
  });
  return Response.redirect(authorize_url, 303);
}
