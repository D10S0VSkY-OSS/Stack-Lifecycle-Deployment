import { afterEach, describe, expect, it, vi } from "vitest";
import { budgetsApi, toSummary } from "./budgets-v2";

const answer = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));

afterEach(() => vi.unstubAllGlobals());

describe("v2 budgets", () => {
  it("reads the per-project summary in the page's shape", () => {
    const summary = toSummary({
      rows: [{ project: "platform", amount: 10, currency: "USD", deployments: 2, spend: 12, over_budget: true }],
      totals: { budget: 10, deployments: 2, spend: 12, projects: 1 },
    });
    expect(summary.rows[0]).toMatchObject({ squad: "platform", over_budget: true });
    expect(summary.totals.squads).toBe(1);
  });

  it("creates a budget for a project and lists budgets by keyset", async () => {
    const fetcher = vi
      .fn()
      .mockReturnValueOnce(answer({ id: "1" }, 201))
      .mockReturnValueOnce(answer({ items: [{ id: "1", project: "platform", amount: 5, currency: "EUR", notes: null }], next_cursor: null }));
    vi.stubGlobal("fetch", fetcher);
    const api = budgetsApi("acme");
    await api.create({ project: "platform", amount: 5, currency: "EUR", notes: null });
    expect(await api.list()).toEqual([{ id: 1, squad: "platform", amount: 5, currency: "EUR", notes: null }]);
    const [url, init] = fetcher.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/api/v2/workspaces/acme/budgets");
    expect(JSON.parse(String(init.body))).toMatchObject({ project: "platform" });
  });
});
