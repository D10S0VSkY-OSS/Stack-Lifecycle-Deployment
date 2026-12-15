import { beforeAll, describe, expect, it, vi } from "vitest";

vi.mock("next/headers", () => ({
  cookies: async () => ({ get: () => undefined }),
  headers: async () => new Headers({ "accept-language": "fr-FR,fr;q=0.9" }),
}));

let GET: (request: Request, ctx: { params: Promise<{ path: string[] }> }) => Promise<Response>;

beforeAll(async () => {
  process.env.API_BASE_URL = "http://api.test";
  ({ GET } = await import("./route"));
});

const call = (path: string[]) =>
  GET(new Request("http://web.test/api/x"), { params: Promise.resolve({ path }) });

describe("BFF proxy path guard", () => {
  it.each([["api", "v2", ".."], ["api", "v2", "."], ["api", "v2", "a/b"], ["api", "v2", "a\\b"]])(
    "refuses %s/%s/%s without calling the API",
    async (...path) => {
      const fetchSpy = vi.spyOn(globalThis, "fetch");
      expect((await call(path)).status).toBe(400);
      expect(fetchSpy).not.toHaveBeenCalled();
      fetchSpy.mockRestore();
    },
  );

  it("forwards a normal path with each segment encoded", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}"));
    await call(["api", "v2", "stacks", "aws vpc"]);
    expect(fetchSpy.mock.calls[0][0]).toBe("http://api.test/api/v2/stacks/aws%20vpc");
    fetchSpy.mockRestore();
  });

  it.each([["api", "v1", "users"], ["users"], ["api", "v3", "x"]])(
    "answers 404 for %s outside /api/v2 without calling the API",
    async (...path) => {
      const fetchSpy = vi.spyOn(globalThis, "fetch");
      expect((await call(path)).status).toBe(404);
      expect(fetchSpy).not.toHaveBeenCalled();
      fetchSpy.mockRestore();
    },
  );
});

describe("BFF proxy bodies and caching headers", () => {
  it("forwards a multipart upload byte for byte and If-None-Match", async () => {
    const { PUT } = await import("./route");
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}"));
    const bytes = new Uint8Array([0x89, 0x50, 0x4e, 0x47, 0xff, 0x00, 0xd8]);
    const form = new FormData();
    form.append("logo", new Blob([bytes], { type: "image/png" }), "logo.png");
    const request = new Request("http://web.test/api/x", {
      method: "PUT",
      body: form,
      headers: { "sec-fetch-site": "same-origin", "if-none-match": '"abc"' },
    });
    await PUT(request, { params: Promise.resolve({ path: ["api", "v2", "x"] }) });
    const init = fetchSpy.mock.calls[0][1] as RequestInit;
    const sent = new Uint8Array(await (init.body as Blob).arrayBuffer());
    const at = sent.findIndex((_, i) => bytes.every((b, j) => sent[i + j] === b));
    expect(at).toBeGreaterThan(0);
    const headers = init.headers as Headers;
    expect(headers.get("content-type")).toMatch(/^multipart\/form-data; boundary=/);
    expect(headers.get("if-none-match")).toBe('"abc"');
    fetchSpy.mockRestore();
  });
});

describe("BFF proxy upload cap", () => {
  const put = async (request: Request) => {
    const { PUT } = await import("./route");
    return PUT(request, { params: Promise.resolve({ path: ["api", "v2", "x", "branding", "logo"] }) });
  };
  const headers = { "sec-fetch-site": "same-origin", "content-type": "multipart/form-data; boundary=b" };

  it("refuses a declared oversized upload without reading it", async () => {
    const { MAX_UPLOAD_BYTES } = await import("./route");
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    const body = new ReadableStream({ pull: (c) => c.enqueue(new Uint8Array(1024)) });
    const request = new Request("http://web.test/api/x", {
      method: "PUT",
      body,
      headers: { ...headers, "content-length": String(MAX_UPLOAD_BYTES + 1) },
      duplex: "half",
    } as RequestInit);
    expect((await put(request)).status).toBe(413);
    expect(request.bodyUsed).toBe(false);
    expect(fetchSpy).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });

  it("cuts a chunked upload at the cap", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    let pulled = 0;
    const body = new ReadableStream({
      pull(controller) {
        pulled += 1;
        controller.enqueue(new Uint8Array(64 * 1024));
      },
    });
    const request = new Request("http://web.test/api/x", {
      method: "PUT",
      body,
      headers,
      duplex: "half",
    } as RequestInit);
    expect((await put(request)).status).toBe(413);
    expect(pulled).toBeLessThan(60); // ~2.2 MB of 64 KB chunks, never the endless rest
    expect(fetchSpy).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });
});
