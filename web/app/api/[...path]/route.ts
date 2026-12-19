export const runtime = "nodejs";

import { apiAuthHeaders, crossSiteRefused, isCrossSite } from "@/lib/server/bff";

const API_BASE_URL = process.env.API_BASE_URL;


/** The only multipart upload is the branding logo: 2 MB plus the multipart framing. */
export const MAX_UPLOAD_BYTES = 2 * 1024 * 1024 + 200 * 1024;

const tooLarge = () =>
  Response.json({ error: { code: "PAYLOAD_TOO_LARGE", status: 413 } }, { status: 413 });

function declaredTooLarge(request: Request): boolean {
  const length = request.headers.get("content-length");
  return length !== null && !(/^\d+$/.test(length) && Number(length) <= MAX_UPLOAD_BYTES);
}

/** The body as a Blob, read chunk by chunk and abandoned past the cap (null). */
async function readCapped(request: Request): Promise<Blob | null> {
  const chunks: Uint8Array[] = [];
  let seen = 0;
  const reader = request.body?.getReader();
  for (let next = await reader?.read(); next && !next.done; next = await reader!.read()) {
    seen += next.value.byteLength;
    if (seen > MAX_UPLOAD_BYTES) {
      await reader!.cancel();
      return null;
    }
    chunks.push(next.value);
  }
  return new Blob(chunks as BlobPart[]);
}

async function proxy(
  request: Request,
  { params }: { params: Promise<{ path: string[] }> },
): Promise<Response> {
  if (isCrossSite(request)) return crossSiteRefused();
  if (!API_BASE_URL) {
    return Response.json(
      { error: "api_base_url_missing", message: "Configura API_BASE_URL en .env.local" },
      { status: 502 },
    );
  }

  const { path } = await params;
  // Only the v2 API goes through; the retired v1 and anything else is not ours to forward.
  if (path[0] !== "api" || path[1] !== "v2") {
    return Response.json({ error: "not_found" }, { status: 404 });
  }
  // Segments arrive decoded: refuse anything that could leave its segment.
  if (path.some((segment) => /^\.{1,2}$/.test(segment) || /[/\\]/.test(segment))) {
    return Response.json({ error: "invalid_path" }, { status: 400 });
  }
  const incoming = new URL(request.url);
  // Keep the trailing slash: API collections live at `/…/` (see next.config).
  const slash = incoming.pathname.endsWith("/") ? "/" : "";
  const target = `${API_BASE_URL}/${path.map(encodeURIComponent).join("/")}${slash}${incoming.search}`;

  const headers = new Headers();
  // if-none-match: the branding logo answers 304 to a browser that already has it.
  // idempotency-key: a retried deploy action must reach the API with its first key.
  // x-forwarded-for: the caller's address from the front proxy, so limits are per person.
  for (const name of ["accept", "content-type", "if-none-match", "idempotency-key", "x-forwarded-for"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }

  // BFF: the token travels in an httpOnly cookie and becomes the API's Bearer here, never
  // reaching browser JS; v1 calls also carry the active workspace.
  for (const [name, value] of Object.entries(await apiAuthHeaders(path.join("/")))) {
    headers.set(name, value);
  }

  // A copy of the body: forwarding the Request's own ArrayBuffer fails at runtime
  // ("detached ArrayBuffer"). JSON goes as text; a multipart upload (the branding logo)
  // as a Blob, since decoding binary bytes as text would corrupt them.
  const multipart = request.headers.get("content-type")?.startsWith("multipart/form-data");
  if (multipart && declaredTooLarge(request)) return tooLarge();
  const body = ["GET", "HEAD"].includes(request.method)
    ? undefined
    : multipart
      ? await readCapped(request)
      : await request.text();
  if (body === null) return tooLarge();

  return fetch(target, { method: request.method, headers, body });
}

export {
  proxy as GET,
  proxy as POST,
  proxy as PUT,
  proxy as PATCH,
  proxy as DELETE,
};
