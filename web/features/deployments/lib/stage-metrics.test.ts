import { describe, expect, it } from "vitest";
import { cumulative, dailyCounts, daysSince, percent, weekOverWeek } from "./metrics";
import { stageOf } from "./stage";

const NOW = Date.parse("2026-12-06T12:00:00Z");
const ago = (days: number) => new Date(NOW - days * 86_400_000).toISOString();

describe("stageOf", () => {
  it("maps worker states to board columns", () => {
    expect(stageOf("SUCCESS")).toBe("deployed");
    expect(stageOf("FAILURE")).toBe("failed");
    expect(stageOf("APPLYING")).toBe("applying");
    expect(stageOf("DESTROYING")).toBe("applying");
    expect(stageOf("PLANNING")).toBe("planning");
  });
  it("puts a successful plan-only run in the planned column, not deployed", () => {
    expect(stageOf("SUCCESS", "Plan")).toBe("planned");
    expect(stageOf("SUCCESS", "Import")).toBe("planned");
    expect(stageOf("SUCCESS", "apply")).toBe("deployed");
    expect(stageOf("SUCCESS", "Update")).toBe("deployed");
    expect(stageOf("SUCCESS", null)).toBe("deployed");
    expect(stageOf("FAILURE", "Plan")).toBe("failed");
    expect(stageOf("PLANNING", "Plan")).toBe("planning");
  });
  it("puts a successful destroy in the destroyed column, never deployed", () => {
    expect(stageOf("SUCCESS", "Destroy")).toBe("destroyed");
    expect(stageOf("DESTROYING", "Destroy")).toBe("applying");
    expect(stageOf("FAILURE", "Destroy")).toBe("failed");
  });
  it("keeps missing or unknown states out of the failed column", () => {
    expect(stageOf(undefined)).toBe("pending");
    expect(stageOf("SOMETHING_NEW")).toBe("pending");
  });
});

describe("metrics", () => {
  it("counts dates per day, oldest first, ignoring older and future ones", () => {
    expect(dailyCounts([ago(0), ago(0.5), ago(2), ago(9), ago(-1)], 3, NOW)).toEqual([1, 0, 2]);
  });
  it("accumulates from what existed before the window", () => {
    expect(cumulative([ago(10), ago(1), ago(0)], 3, NOW)).toEqual([1, 2, 3]);
  });
  it("compares the last week with the one before", () => {
    expect(weekOverWeek([ago(1), ago(2), ago(8)], NOW)).toEqual({
      current: 2,
      previous: 1,
      change: 100,
    });
    expect(weekOverWeek([ago(1)], NOW).change).toBeNull();
  });
  it("rounds shares and survives empty totals", () => {
    expect(percent(1, 3)).toBe(33);
    expect(percent(0, 0)).toBe(0);
    expect(daysSince(ago(3.2), NOW)).toBe(3);
    expect(daysSince(ago(-2), NOW)).toBe(0);
  });
});
