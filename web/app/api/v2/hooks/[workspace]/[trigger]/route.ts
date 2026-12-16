export const runtime = "nodejs";

/** The API's own limit for a webhook call. */
export const MAX_HOOK_BYTES = 256 * 1024;

/** What the API reads to know the caller and the call; nothing else goes through. */
const FORWARDED = [
  "authorization", "content-type", "idempotency-key",
  "x-github-delivery", "x-github-event", "x-hub-signature-256",
  "x-gitlab-event-uuid", "x-gitlab-token",
  "x-sld-signature", "x-sld-timestamp",
]; // prettier-ignore

const refuse = (status: number, code: string) => Response.json({ error: { code, status } }, { status });

/** The body byte for byte (it is signed), or null past the limit. */
async function readCapped(request: Request): Promise<Uint8Array<ArrayBuffer> | null> {
  const chunks: Uint8Array[] = [];
  let size = 0;
  const reader = request.body?.getReader();
  for (let next = await reader?.read(); next && !next.done; next = await reader!.read()) {
    size += next.value.byteLength;
    if (size > MAX_HOOK_BYTES) {
      await reader!.cancel();
      return null;
    }
    chunks.push(next.value);
  }
  const body = new Uint8Array(size);
  let at = 0;
  for (const chunk of chunks) {
    body.set(chunk, at);
    at += chunk.byteLength;
  }
  return body;
}

/**
 * Calls from outside systems, the only part of the API the portal opens without a session.
 * The API checks the trigger's secret. Cookies are never read: a browser gains nothing here.
 */
export async function POST(
  request: Request,
  { params }: { params: Promise<{ workspace: string; trigger: string }> },
): Promise<Response> {
  const { workspace, trigger } = await params;
  if (!/^[0-9a-f-]{36}$/i.test(workspace) || !/^\d{1,10}$/.test(trigger)) return refuse(404, "NOT_FOUND");
  if (!process.env.API_BASE_URL) return refuse(502, "UNAVAILABLE");
  const body = await readCapped(request);
  if (!body) return refuse(413, "PAYLOAD_TOO_LARGE");
  const headers = new Headers();
  for (const name of FORWARDED) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  return fetch(`${process.env.API_BASE_URL}/api/v2/hooks/${workspace}/${trigger}`, { method: "POST", headers, body });
}
