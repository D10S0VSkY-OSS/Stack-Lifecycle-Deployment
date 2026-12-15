export const runtime = "nodejs";

import { failure, languageHeader, sessionToken } from "@/lib/server/bff";

/** Who is signed in, from v2 `/me` (needs no workspace). Never returns the token. */
export async function GET(): Promise<Response> {
  const base = process.env.API_BASE_URL;
  if (!base) return failure(502, "API_BASE_URL_MISSING");
  const token = await sessionToken();
  if (!token) return failure(401, "UNAUTHENTICATED");
  const me = await fetch(new URL("/api/v2/me", base), {
    headers: { ...(await languageHeader()), authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (!me.ok) return failure(me.status, "USER_UNAVAILABLE");
  type V2Me = {
    username: string;
    fullname: string;
    email: string;
    locale: string | null;
    effective_locale: string;
  };
  const { username, fullname, email, locale, effective_locale } = (await me.json()) as V2Me;
  return Response.json({ username, fullname, email: email ?? "", locale, effective_locale });
}
