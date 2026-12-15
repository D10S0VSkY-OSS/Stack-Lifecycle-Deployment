import { describe, expect, it } from "vitest";
import { nextRuns, parseCron } from "./cron-next";

const iso = (runs: number[] | null) => runs?.map((t) => new Date(t).toISOString());

describe("nextRuns", () => {
  const friday = Date.parse("2026-12-04T10:00:00Z");

  it("reads weekdays in the schedule's zone", () => {
    expect(iso(nextRuns("0 6 * * 1-5", "Europe/Madrid", 3, friday))).toEqual([
      "2026-12-07T05:00:00.000Z",
      "2026-12-08T05:00:00.000Z",
      "2026-12-09T05:00:00.000Z",
    ]);
  });

  it("follows daylight saving (Madrid moves to UTC+2 on 29 March 2026)", () => {
    const before = Date.parse("2026-03-28T12:00:00Z");
    expect(iso(nextRuns("0 8 * * *", "Europe/Madrid", 2, before))).toEqual([
      "2026-03-29T06:00:00.000Z",
      "2026-03-30T06:00:00.000Z",
    ]);
  });

  it("handles steps and half-hour zones", () => {
    expect(iso(nextRuns("0 */6 * * *", "UTC", 2, friday))).toEqual([
      "2026-12-04T12:00:00.000Z",
      "2026-12-04T18:00:00.000Z",
    ]);
    expect(iso(nextRuns("30 9 * * *", "Asia/Kolkata", 1, friday))).toEqual(["2026-12-05T04:00:00.000Z"]);
  });

  it("treats a restricted day of month and day of week as either", () => {
    expect(iso(nextRuns("0 0 1 * mon", "UTC", 2, friday))).toEqual([
      "2026-12-07T00:00:00.000Z",
      "2026-12-14T00:00:00.000Z",
    ]);
  });

  it("answers null for what it cannot read", () => {
    expect(nextRuns("0 6 * * L", "UTC")).toBeNull();
    expect(nextRuns("0 6 * *", "UTC")).toBeNull();
    expect(nextRuns("0 6 * * *", "Not/AZone")).toBeNull();
    expect(parseCron("61 * * * *")).toBeNull();
  });
});
