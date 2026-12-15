import { describe, expect, it } from "vitest";
import { cssColor, isChartColor, resolvedColor, withColorFirst } from "./chart-color";

describe("chart colour", () => {
  it("takes a hex or a theme token, nothing else", () => {
    expect(isChartColor("#22C55E")).toBe(true);
    expect(isChartColor("success")).toBe(true);
    expect(isChartColor("chart-8")).toBe(true);
    for (const bad of ["green", "#fff", "chart-9", "var(--x)", "url(x)", 3]) {
      expect(isChartColor(bad)).toBe(false);
    }
  });

  it("reads tokens from the theme", () => {
    expect(cssColor("success")).toBe("var(--success)");
    expect(cssColor("#112233")).toBe("#112233");
    expect(resolvedColor("success", () => " #00ff00 ")).toBe("#00ff00");
  });

  it("puts the chart's colour first without repeating it", () => {
    expect(withColorFirst("#B", ["#a", "#b", "#c"])).toEqual(["#B", "#a", "#c"]);
    expect(withColorFirst(undefined, ["#a"])).toEqual(["#a"]);
  });
});
