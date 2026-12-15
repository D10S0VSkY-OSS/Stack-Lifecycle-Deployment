export const runtime = "nodejs";

/** The sign-in providers this install has configured (public: the login page needs them). */
export async function GET(): Promise<Response> {
  const base = process.env.API_BASE_URL;
  if (!base) return Response.json([]);
  const upstream = await fetch(new URL("/api/v2/auth/sso/providers", base), { cache: "no-store" });
  return Response.json(upstream.ok ? await upstream.json() : []);
}
