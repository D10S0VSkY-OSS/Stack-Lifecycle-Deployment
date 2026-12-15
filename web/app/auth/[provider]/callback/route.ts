export const runtime = "nodejs";

import { cookies } from "next/headers";
import { SSO_LINK_COOKIE, SSO_PENDING_COOKIE, localRedirect, sessionToken } from "@/lib/server/bff";
import { startSession } from "@/lib/server/session";

type Callback = { code: string; state: string; pending: string };
type Flow = (base: string, provider: string, body: Callback) => Promise<string>;

const SIGN_IN_FAILED = "/auth/login?error=sso";
const LINK_OUTCOME: Record<number, string> = { 204: "done", 409: "taken" };

const post = (base: string, path: string, body: Callback, headers: Record<string, string> = {}) =>
  fetch(new URL(path, base), {
    method: "POST",
    headers: { "content-type": "application/json", ...headers },
    body: JSON.stringify(body),
    cache: "no-store",
  });

/** SSO step 4-5: the API checks state, PKCE and the id_token; the browser only gets a cookie. */
const signIn: Flow = async (base, provider, body) => {
  const upstream = await post(base, `/api/v2/auth/sso/${provider}/callback`, body);
  if (!upstream.ok) return SIGN_IN_FAILED;
  const session = (await upstream.json()) as { access_token: string; return_to: string };
  return startSession(session.access_token, session.return_to);
};

/** A link: the API links only for the session whose user id it sealed at the start. */
const link: Flow = async (base, provider, body) => {
  const token = await sessionToken();
  if (!token) return SIGN_IN_FAILED;
  const path = `/api/v2/me/sso-identities/${provider}/callback`;
  const upstream = await post(base, path, body, { authorization: `Bearer ${token}` });
  return `/account?link=${LINK_OUTCOME[upstream.status] ?? "error"}`;
};

// The provider redirects both flows here (one registered URI); the cookie says which.
const FLOWS: ReadonlyArray<readonly [string, Flow]> = [
  [SSO_LINK_COOKIE, link],
  [SSO_PENDING_COOKIE, signIn],
];

export async function GET(request: Request, { params }: { params: Promise<{ provider: string }> }) {
  const { provider } = await params;
  const url = new URL(request.url);
  const jar = await cookies();
  const found = FLOWS.find(([name]) => jar.get(name)?.value);
  const pending = found ? jar.get(found[0])?.value : undefined;
  for (const [name] of FLOWS) jar.delete({ name, path: "/auth/" });
  const base = process.env.API_BASE_URL;
  const code = url.searchParams.get("code");
  const state = url.searchParams.get("state");
  if (!found || !base || !pending || !code || !state || !/^[a-z]+$/.test(provider)) {
    return localRedirect(SIGN_IN_FAILED);
  }
  return localRedirect(await found[1](base, provider, { code, state, pending }));
}
