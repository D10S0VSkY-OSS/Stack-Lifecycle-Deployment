import { cookies, headers } from "next/headers";
import { isLocale, LOCALE_COOKIE } from "@/lib/locales";

/** Cookie with the SLD JWT (set by /api/auth/login); httpOnly, never read by browser JS. */
export const SLD_TOKEN_COOKIE = "sld_token";
/** The active workspace (slug); validated by the API on every call that carries it. */
export const SLD_WORKSPACE_COOKIE = "sld_workspace";
/** The API-sealed PKCE/state/nonce between SSO start and callback (path /auth/, 10 min). */
export const SSO_PENDING_COOKIE = "sld_sso";
/** The same, for linking an account to the signed-in user: its callback needs the session. */
export const SSO_LINK_COOKIE = "sld_sso_link";

/** Secure follows the public URL the people use, not NODE_ENV: a local `next start` is http. */
export function cookieOptions(maxAge?: number) {
  const secure = (process.env.SLD_WEB_URL ?? "").startsWith("https://");
  return { httpOnly: true, sameSite: "lax" as const, path: "/", secure, maxAge };
}

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

/**
 * A state-changing request that did not come from our own pages (CSRF). SameSite=Lax
 * already keeps the cookie off cross-site POSTs; this also stops same-site siblings
 * and fails closed when the browser sends neither Sec-Fetch-Site nor Origin.
 */
export function isCrossSite(request: Request): boolean {
  if (SAFE_METHODS.has(request.method)) return false;
  const fetchSite = request.headers.get("sec-fetch-site");
  if (fetchSite) return fetchSite !== "same-origin";
  const origin = request.headers.get("origin");
  const ours = process.env.SLD_WEB_URL ? new URL(process.env.SLD_WEB_URL).origin : new URL(request.url).origin;
  return origin !== ours;
}

/**
 * A redirect to a path of this site with a relative Location: the browser keeps the host
 * it used. `Response.redirect` needs an absolute URL, and `request.url` behind `next start`
 * or a proxy may name another host (localhost), which would lose the session cookies.
 */
export function localRedirect(path: string): Response {
  // Callers pass paths they built or already checked; this only keeps them on this host.
  const local = /^\/(?![/\\])[^\\]*$/.test(path) ? path : "/";
  return new Response(null, { status: 303, headers: { location: local } });
}

export const crossSiteRefused = () => Response.json({ error: "cross_site_request" }, { status: 403 });

/**
 * Only a path on this host, read the strictest way (same rule as the API's
 * safe_return_path): printable ASCII, one leading slash, no backslash, no encoded
 * separators or control characters. Anything else would be an open redirect.
 */
export function safeReturnPath(value: string | null | undefined): string {
  const path = value ?? "";
  const plain = /^[\x21-\x7e]+$/.test(path) && !path.includes("\\");
  const local = path.startsWith("/") && !path.startsWith("//");
  const traps = /%(2f|5c|[01][0-9a-f]|7f)/i.test(path);
  return plain && local && !traps ? path : "/";
}

/** Bearer from the session cookie; v2 carries the workspace in every path. */
export async function apiAuthHeaders(_path?: string): Promise<Record<string, string>> {
  const token = (await cookies()).get(SLD_TOKEN_COOKIE)?.value;
  return {
    ...(token ? { authorization: `Bearer ${token}` } : {}),
    ...(await languageHeader()),
  };
}

/**
 * The browser-level language for the API's resolution (mine, workspace, this, es): the one
 * picked on the sign-in page, else the browser's own Accept-Language.
 */
export async function languageHeader(): Promise<Record<string, string>> {
  const picked = (await cookies()).get(LOCALE_COOKIE)?.value;
  const header = isLocale(picked) ? picked : (await headers()).get("accept-language");
  return header ? { "accept-language": header.slice(0, 256) } : {};
}

export async function sessionToken(): Promise<string | null> {
  return (await cookies()).get(SLD_TOKEN_COOKIE)?.value ?? null;
}

export function failure(status: number, code: string) {
  return Response.json({ error: { code, message: code.toLowerCase(), status } }, { status });
}

/**
 * Forwards a body to the API with the session's bearer token and streams the answer back
 * byte for byte (SSE included). 401 without a session, 502 without an API configured.
 */
export async function forward(request: Request, path: string, headers: Record<string, string>) {
  const base = process.env.API_BASE_URL;
  if (!base) return failure(502, "API_BASE_URL_MISSING");
  const token = await sessionToken();
  if (!token) return failure(401, "UNAUTHENTICATED");
  const upstream = await fetch(new URL(path, base), {
    method: "POST",
    headers: { ...headers, ...(await apiAuthHeaders(path)) },
    body: request.body,
    signal: request.signal,
    cache: "no-store",
    // A streamed request body needs half duplex in Node's fetch.
    duplex: "half",
  } as RequestInit);
  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      "content-type": upstream.headers.get("content-type") ?? "application/json",
      "cache-control": "no-cache, no-transform",
      "x-accel-buffering": "no",
    },
  });
}
