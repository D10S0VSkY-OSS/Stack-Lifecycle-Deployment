import { afterEach, describe, expect, it, vi } from "vitest";
import { sldAll } from "@/lib/sld";
import { deployRuns } from "./runs-api";

const answer = (body: unknown, status = 202) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));

afterEach(() => vi.unstubAllGlobals());

describe("deployRuns", () => {
  it("posts a run to the v2 sub-resource with the key and no body", async () => {
    const fetcher = vi.fn(() => answer({ task_id: "t-1" }));
    vi.stubGlobal("fetch", fetcher);
    await deployRuns("acme").run("7", "applies", "k-1");
    const [url, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/api/v2/workspaces/acme/deployments/7/applies");
    expect(init.method).toBe("POST");
    expect(init.headers).toEqual({ "Idempotency-Key": "k-1" });
    expect(init.body).toBeUndefined();
  });

  it("keeps the JSON content type next to the key and makes a new key per call", async () => {
    const fetcher = vi.fn(() => answer({}, 200));
    vi.stubGlobal("fetch", fetcher);
    const runs = deployRuns("acme");
    await runs.approve("7", true);
    await runs.approve("7", true);
    const heads = fetcher.mock.calls.map((c) => (c as unknown as [string, RequestInit])[1].headers);
    const [first, second] = heads as Record<string, string>[];
    expect(first!["content-type"]).toBe("application/json");
    expect(first!["Idempotency-Key"]).not.toBe(second!["Idempotency-Key"]);
  });

  it("refuses ids that could leave their path segment", () => {
    expect(() => deployRuns("acme").run("../7", "plans")).toThrow();
    expect(() => deployRuns("../x").protect("7", true)).toThrow();
  });
});

describe("sldAll", () => {
  it("follows next_cursor until the last page", async () => {
    const fetcher = vi
      .fn()
      .mockReturnValueOnce(answer({ items: [1, 2], next_cursor: "2" }, 200))
      .mockReturnValueOnce(answer({ items: [3], next_cursor: null }, 200));
    vi.stubGlobal("fetch", fetcher);
    expect(await sldAll<number>("/api/v2/workspaces/acme/budgets", 2)).toEqual([1, 2, 3]);
    const urls = fetcher.mock.calls.map((c) => (c as unknown as [string])[0]);
    expect(urls[1]).toBe("/api/api/v2/workspaces/acme/budgets?limit=2&cursor=2");
  });

  it("stops once it holds max items", async () => {
    const fetcher = vi.fn(() => answer({ items: [1, 2], next_cursor: "more" }, 200));
    vi.stubGlobal("fetch", fetcher);
    expect(await sldAll<number>("/api/v2/workspaces/acme/activity", 2, 3)).toEqual([1, 2, 1]);
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
});

describe("v2 refusals", () => {
  it("show the API's message, not just the status", async () => {
    const body = { error: { code: "DEPLOYMENT_BUSY", message: "a task is still running", status: 409 } };
    vi.stubGlobal("fetch", vi.fn(() => answer(body, 409)));
    await expect(deployRuns("acme").run("7", "plans", "k")).rejects.toThrow("a task is still running");
  });
});
