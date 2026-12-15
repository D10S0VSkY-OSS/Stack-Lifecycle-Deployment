import { afterEach, describe, expect, it, vi } from "vitest";
import { schedulesApi } from "./schedules-v2";

const answer = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));
const calls = (fetcher: ReturnType<typeof vi.fn>) =>
  fetcher.mock.calls.map((c) => [(c as unknown as [string, RequestInit])[0], (c as unknown as [string, RequestInit])[1].method]);

afterEach(() => vi.unstubAllGlobals());

describe("schedulesApi", () => {
  it("creates, changes and runs a schedule in the workspace", async () => {
    const fetcher = vi.fn(() => answer({ id: "3" }, 201));
    vi.stubGlobal("fetch", fetcher);
    const api = schedulesApi("acme");
    await api.create({ action: "plan", cron: "0 6 * * 1-5", timezone: "UTC", deployment_id: 7 });
    await api.change("3", { enabled: false });
    await api.runNow("3");
    expect(calls(fetcher)).toEqual([
      ["/api/api/v2/workspaces/acme/schedules", "POST"],
      ["/api/api/v2/workspaces/acme/schedules/3", "PATCH"],
      ["/api/api/v2/workspaces/acme/schedules/3/runs", "POST"],
    ]);
    const body = (fetcher.mock.calls[0] as unknown as [string, RequestInit])[1].body;
    expect(JSON.parse(String(body))).toMatchObject({ deployment_id: 7 });
  });

  it("can be built before the workspace is known", () => {
    expect(() => schedulesApi("")).not.toThrow();
  });

  it("never puts a crafted id in a path", () => {
    expect(() => schedulesApi("acme").path("../users")).toThrow("Invalid path id");
  });
});
