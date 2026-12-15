import { describe, expect, it } from "vitest";
import { isOutputRef, outputRef, stepOutputRef, withVariable } from "./output-ref";

describe("output references", () => {
  it("builds the token the API resolves", () => {
    expect(outputRef(7, "vpc_id")).toBe("${deployments.7.outputs.vpc_id}");
    expect(isOutputRef(outputRef(7, "vpc_id"))).toBe(true);
    expect(isOutputRef(`x ${outputRef(7, "vpc_id")}`)).toBe(true);
    expect(isOutputRef("${var.region}")).toBe(false);
    expect(stepOutputRef("net", "subnets")).toBe("${net.outputs.subnets}");
    expect(isOutputRef(stepOutputRef("net", "subnets"))).toBe(true);
  });

  it("sets one variable and keeps the rest", () => {
    expect(JSON.parse(withVariable('{"a":1}', "vpc", "ref"))).toEqual({ a: 1, vpc: "ref" });
    expect(JSON.parse(withVariable("{oops", "vpc", "ref"))).toEqual({ vpc: "ref" });
  });
});
