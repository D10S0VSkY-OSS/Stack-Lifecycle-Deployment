import { beforeEach, describe, expect, it, vi } from "vitest";

const token = vi.fn<() => string | undefined>();
const workspace = vi.fn<() => string | undefined>();
const jar: Record<string, () => string | undefined> = { sld_token: token, sld_workspace: workspace };
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (name: string) => {
      const value = jar[name]?.();
      return value ? { value } : undefined;
    },
  }),
  headers: async () => new Headers(),
}));

const { POST } = await import("./route");
const runInput = JSON.stringify({ threadId: "t1", runId: "r1", messages: [] });
const post = () => new Request("http://web.test/api/assistant", {
    method: "POST",
    body: runInput,
    headers: { "sec-fetch-site": "same-origin" },
  });

function sseStream(chunks: string[]) {
  return new ReadableStream({
    start(controller) {
      chunks.forEach((chunk) => controller.enqueue(new TextEncoder().encode(chunk)));
      controller.close();
    },
  });
}

describe("POST /api/assistant", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.stubEnv("API_BASE_URL", "http://api.test");
    token.mockReturnValue("jwt-1");
    workspace.mockReturnValue("acme");
  });

  it("forwards the run with the bearer token and streams the answer back unchanged", async () => {
    const events = ['data: {"type":"RUN_STARTED"}\n\n', 'data: {"type":"RUN_FINISHED"}\n\n'];
    const headers = { "content-type": "text/event-stream" };
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response(sseStream(events), { headers }));

    const response = await POST(post());

    const [url, init] = fetchMock.mock.calls[0]!;
    expect(String(url)).toBe("http://api.test/api/v2/workspaces/acme/assistant/agui");
    expect((init?.headers as Record<string, string>).authorization).toBe("Bearer jwt-1");
    expect(await new Response(init?.body).text()).toBe(runInput);
    expect(response.headers.get("content-type")).toBe("text/event-stream");
    expect(await response.text()).toBe(events.join(""));
  });

  it("answers 401 without a session and never calls the API", async () => {
    token.mockReturnValue(undefined);
    const fetchMock = vi.spyOn(globalThis, "fetch");
    expect((await POST(post())).status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("answers 409 without a workspace and never calls the API", async () => {
    workspace.mockReturnValue(undefined);
    const fetchMock = vi.spyOn(globalThis, "fetch");
    expect((await POST(post())).status).toBe(409);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("keeps the API status (e.g. assistant not installed)", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 404 }));
    expect((await POST(post())).status).toBe(404);
  });
});

describe("POST /api/assistant from another site", () => {
  it("is refused before anything is forwarded", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    fetchSpy.mockClear();
    const forged = new Request("http://web.test/api/assistant", {
      method: "POST",
      body: "{}",
      headers: { "sec-fetch-site": "cross-site" },
    });
    expect((await POST(forged)).status).toBe(403);
    expect(fetchSpy).not.toHaveBeenCalled();
  });
});
