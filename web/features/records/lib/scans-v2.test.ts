import { afterEach, describe, expect, it, vi } from "vitest";
import { scansApi, toScan, type ScanV2 } from "./scans-v2";

afterEach(() => vi.unstubAllGlobals());

describe("scans on v2", () => {
  it("shows a scan's project by slug, not by its legacy squad", () => {
    const row = { id: "3", project_id: "p-1", project: "legacy", scanner: "checkov" } as ScanV2;
    expect(toScan(row, new Map([["p-1", "payments"]]))).toMatchObject({ id: 3, squad: "payments" });
  });

  it("starts account and stack scans with a fresh Idempotency-Key", async () => {
    const calls: { url: string; key: string | null; body: string }[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit = {}) => {
      calls.push({ url: url.replace(/^.*\/api\/v2/, ""), key: new Headers(init.headers).get("Idempotency-Key"), body: String(init.body) });
      return Response.json({ id: "1" }, { status: 202 });
    }));
    await scansApi("acme").scanAccount("aws", 4);
    await scansApi("acme").scanStack(9);
    expect(calls.map((c) => [c.url, c.body])).toEqual([
      ["/workspaces/acme/scans", '{"provider":"aws","binding_id":4}'],
      ["/workspaces/acme/stacks/9/scans", "{}"],
    ]);
    expect(calls[0].key).not.toBe(calls[1].key);
  });
});
