import { cookies, headers } from "next/headers";
import { cookieOptions } from "./bff";
import { startSession } from "./session";

/** Signed by the API after a sign-in: this device is limited on its own budget. */
const DEVICE_COOKIE = "sld_device";
const DEVICE_HEADER = "x-device-token";
const DEVICE_SECONDS = 90 * 24 * 3600;

/** Trades username and password for the API's JWT, kept in an httpOnly cookie (the token
 *  never reaches browser JS). Answers where to go next. */
export async function signIn(base: string, username: string, password: string, returnTo: string): Promise<Response> {
  const jar = await cookies();
  const device = jar.get(DEVICE_COOKIE)?.value;
  const forwardedFor = (await headers()).get("x-forwarded-for");
  const upstream = await fetch(`${base}/api/v2/auth/token`, {
    method: "POST",
    headers: {
      "content-type": "application/json",
      ...(device ? { [DEVICE_HEADER]: device } : {}),
      // The caller's address as the front proxy saw it: the API limits attempts by it.
      ...(forwardedFor ? { "x-forwarded-for": forwardedFor } : {}),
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
  return Response.json({ next: await startSession(access_token, returnTo) });
}
