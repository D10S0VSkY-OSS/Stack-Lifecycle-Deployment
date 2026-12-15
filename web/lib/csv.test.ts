import { describe, expect, it } from "vitest";
import { csvCell, toCsv } from "./csv";

describe("csv", () => {
  it("defuses formula injection", () => {
    expect(csvCell("=SUM(A1)")).toBe("'=SUM(A1)");
    expect(csvCell("@cmd")).toBe("'@cmd");
    expect(csvCell("-1")).toBe("'-1");
    expect(csvCell("plain")).toBe("plain");
  });

  it("quotes separators and flattens nested values", () => {
    expect(csvCell('a,"b"')).toBe('"a,""b"""');
    expect(csvCell(["x", "y"])).toBe('"[""x"",""y""]"');
    expect(csvCell(null)).toBe("");
  });

  it("builds header and rows", () => {
    expect(toCsv([{ a: 1, b: "x" }, { a: 2, b: null }])).toBe("a,b\n1,x\n2,");
  });
});
