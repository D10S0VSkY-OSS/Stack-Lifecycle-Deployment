import { afterEach, describe, expect, it, vi } from "vitest";
import { runDeploy } from "./run-deploy";

afterEach(() => vi.unstubAllGlobals());

function api() {
  const calls: { url: string; method: string; key: string | null }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      const key = new Headers(init.headers).get("Idempotency-Key");
      calls.push({ url, method: init.method ?? "GET", key });
      return Response.json({ deployment_id: "7", action: "plan", task_id: "t1", status: "queued" }, { status: 202 });
    }),
  );
  return calls;
}

describe("runDeploy", () => {
  it("queues a plan or an apply in v2 with a fresh key each time", async () => {
    const calls = api();
    await runDeploy("acme")("plan", 7);
    await runDeploy("acme")("apply", 7);
    expect(calls.map((c) => [c.method, c.url.replace(/^.*\/api\/v2/, "")])).toEqual([
      ["POST", "/workspaces/acme/deployments/7/plans"],
      ["POST", "/workspaces/acme/deployments/7/applies"],
    ]);
    expect(calls[0].key).toMatch(/^web-/);
    expect(calls[0].key).not.toBe(calls[1].key);
  });
});
