import { describe, expect, it } from "vitest";
import { annotationMarks } from "./annotation-marks";

const notes = [
  { day: "2026-10-03", text: "Release" },
  { day: "2026-12-24", text: "Outside" },
];

describe("annotation marks", () => {
  it("puts a note on its day", () => {
    expect(annotationMarks(["2026-10-02", "2026-10-03"], notes)).toEqual([
      { xAxis: "2026-10-03", name: "Release" },
    ]);
  });

  it("puts a note on its month bucket", () => {
    expect(annotationMarks(["2026-09", "2026-10", "2026-11"], notes)).toEqual([
      { xAxis: "2026-10", name: "Release" },
    ]);
  });

  it("leaves out notes outside the axis", () => {
    expect(annotationMarks(["2026-01-01"], notes)).toEqual([]);
  });
});
