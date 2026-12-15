import { describe, expect, it } from "vitest";
import { defaultParams, runVariant } from "./policy";

describe("policy helpers", () => {
  it("collects only declared defaults", () => {
    const schema = { days: { type: "integer", default: 90 }, tag: { type: "string" } };
    expect(defaultParams(schema)).toEqual({ days: 90 });
    expect(defaultParams(undefined)).toEqual({});
  });

  it("maps run statuses to badge variants", () => {
    expect(runVariant("SUCCESS")).toBe("default");
    expect(runVariant("running")).toBe("secondary");
    expect(runVariant("FAILED")).toBe("destructive");
  });
});
