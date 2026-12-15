import { describe, expect, it } from "vitest";
import { age, cpu, fieldText, memory } from "./format";

const yesNo = (v: boolean) => (v ? "yes" : "no");

describe("cluster formatting", () => {
  it("shows ages as kubectl does", () => {
    const now = Date.parse("2026-12-09T12:00:00Z");
    expect(age("2026-12-06T12:00:00Z", now)).toBe("3d");
    expect(age("2026-12-09T11:55:00Z", now)).toBe("5m");
    expect(age(null, now)).toBe("—");
  });

  it("flattens summary fields", () => {
    expect(fieldText(["a", "b"], yesNo)).toBe("a, b");
    expect(fieldText([], yesNo)).toBe("—");
    expect(fieldText(true, yesNo)).toBe("yes");
    expect(fieldText({ cpu: "10" }, yesNo)).toBe("cpu=10");
    expect(fieldText(0, yesNo)).toBe("0");
  });

  it("turns quantities into millicores and MiB", () => {
    expect(cpu("413849691n")).toBe("414m");
    expect(cpu("250m + 2")).toBe("2250m");
    expect(memory("981184Ki")).toBe("958 MiB");
    expect(memory("12Mi + 4Mi")).toBe("16 MiB");
    expect(memory("weird")).toBe("weird");
  });
});
