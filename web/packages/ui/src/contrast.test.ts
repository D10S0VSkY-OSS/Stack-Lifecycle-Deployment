import { describe, expect, it } from "vitest";
import { contrastRatio, readableInk } from "./contrast";

describe("contrastRatio", () => {
  it("measures the WCAG extremes and the AA boundary grey", () => {
    expect(contrastRatio("#FFFFFF", "#000000")).toBeCloseTo(21, 5);
    expect(contrastRatio("#777777", "#FFFFFF")).toBeLessThan(4.5);
    expect(contrastRatio("#767676", "#FFFFFF")).toBeGreaterThanOrEqual(4.5);
  });
});

describe("readableInk", () => {
  it("picks white on dark stops and ink on light ones", () => {
    expect(readableInk(["#1F2937", "#111827"])).toBe("#FFFFFF");
    expect(readableInk(["#F5F2EA", "#FFFFFF"])).toBe("#111827");
  });

  it("gives up when no ink reads on both ends of the gradient", () => {
    expect(readableInk(["#FFFFFF", "#000000"])).toBeNull();
  });
});
