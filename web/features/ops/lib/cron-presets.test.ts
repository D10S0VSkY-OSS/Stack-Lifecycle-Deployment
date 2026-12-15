import { describe, expect, it } from "vitest";
import { cronOf, presetOf, type Preset } from "./cron-presets";

const presets: [Preset, string][] = [
  [{ kind: "weekdays", hour: 6, minute: 0 }, "0 6 * * 1-5"],
  [{ kind: "daily", hour: 20, minute: 30 }, "30 20 * * *"],
  [{ kind: "weekly", weekday: 1, hour: 8, minute: 0 }, "0 8 * * 1"],
  [{ kind: "hours", every: 6, minute: 0 }, "0 */6 * * *"],
];

describe("presets", () => {
  it.each(presets)("%o writes %s and reads back", (preset, cron) => {
    expect(cronOf(preset)).toBe(cron);
    expect(presetOf(cron)).toEqual(preset);
  });

  it("leaves other shapes to the advanced mode", () => {
    expect(presetOf("0 */2 * * *")).toBeNull(); // below the 3-hour minimum
    expect(presetOf("0 6 1 * *")).toBeNull();
    expect(presetOf("0 25 * * *")).toBeNull();
  });
});
