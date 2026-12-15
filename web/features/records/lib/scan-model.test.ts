import { describe, expect, it } from "vitest";
import { safeUrl, scanModel } from "./scan-model";

describe("scanModel", () => {
  it("reads the structured summary", () => {
    const m = scanModel(
      JSON.stringify({ severity: { high: 2 }, findings: [{ severity: "high" }], shown: 1, total_fail: 2 }),
    );
    expect(m).toEqual({ severity: { high: 2 }, findings: [{ severity: "high" }], shown: 1, totalFail: 2, error: null });
  });

  it("tolerates legacy free text and null", () => {
    expect(scanModel("not json").findings).toEqual([]);
    expect(scanModel(null).severity).toEqual({});
  });

  it("only allows http links", () => {
    expect(safeUrl("javascript:alert(1)")).toBeUndefined();
    expect(safeUrl("https://x.io/a")).toBe("https://x.io/a");
  });
});
