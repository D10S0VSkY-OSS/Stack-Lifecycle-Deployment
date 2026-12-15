import { describe, expect, it } from "vitest";
import type { Deployment, Stack } from "@/lib/sld";
import { defaultInsights, perDay } from "./insights";

const deploy = (over: Partial<Deployment>) =>
  ({
    action: "Apply",
    environment: "dev",
    squad: "core",
    created_at: "2026-12-05T10:00:00Z",
    ...over,
  }) as Deployment;
const NOW = Date.parse("2026-12-06T12:00:00Z");

describe("default insights", () => {
  it("counts deployments per day, empty days included", () => {
    const rows = perDay(
      [deploy({}), deploy({}), deploy({ created_at: "2026-11-01T00:00:00Z" })],
      3,
      NOW,
    );
    expect(rows).toEqual([
      ["2026-12-04", 0],
      ["2026-12-05", 2],
      ["2026-12-06", 0],
    ]);
  });

  it("seeds five charts that fit the 12-column grid", () => {
    const insights = defaultInsights(
      [deploy({}), deploy({ action: "Destroy" })],
      [{ iac_type: "terraform" } as Stack],
    );
    expect(insights.map((i) => i.id)).toEqual([
      "activity",
      "actions",
      "environments",
      "squads",
      "iac",
    ]);
    for (const { box } of insights) expect(box.x + box.w).toBeLessThanOrEqual(12);
    const actions = insights.find((i) => i.id === "actions")?.input;
    expect(actions?.rows).toEqual([
      ["Apply", 1],
      ["Destroy", 1],
    ]);
  });

  it("works with no data", () => {
    expect(defaultInsights([], [])).toHaveLength(5);
  });
});
