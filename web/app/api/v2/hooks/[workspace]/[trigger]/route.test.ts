import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { MAX_HOOK_BYTES, POST } from "./route";

const WS = "3f0c1c9e-5d0b-4c55-9d5e-0a4a5d1f7b11";

beforeAll(() => void (process.env.API_BASE_URL = "http://api.test"));
afterEach(() => vi.restoreAllMocks());

const call = (body: BodyInit, headers: HeadersInit = {}, workspace = WS, trigger = "7") =>
  POST(new Request("http://web.test/x", { method: "POST", body, headers }), {
    params: Promise.resolve({ workspace, trigger }),
  });

describe("incoming webhooks through the portal", () => {
  it("forwards the signed bytes and the proof, never a cookie", async () => {
    const api = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 202 }));
    const bytes = new Uint8Array([123, 34, 255, 0, 34, 125]);
    const answer = await call(bytes, { "x-hub-signature-256": "sha256=1", cookie: "sld_token=t", "x-other": "1" });
    expect(answer.status).toBe(202);
    const [url, init] = api.mock.calls[0] as [string, RequestInit];
    expect(url).toBe(`http://api.test/api/v2/hooks/${WS}/7`);
    expect(Array.from(init.body as Uint8Array)).toEqual(Array.from(bytes));
    expect(Object.fromEntries(init.headers as Headers)).toEqual({ "x-hub-signature-256": "sha256=1" });
  });

  it("refuses other paths and big bodies without calling the API", async () => {
    const api = vi.spyOn(globalThis, "fetch");
    expect((await call("{}", {}, "../users")).status).toBe(404);
    expect((await call("{}", {}, WS, "7/../8")).status).toBe(404);
    expect((await call("x".repeat(MAX_HOOK_BYTES + 1))).status).toBe(413);
    expect(api).not.toHaveBeenCalled();
  });
});
