import { describe, expect, it } from "vitest";
import type { PolicyDecision } from "@/lib/sld";
import { policyBlocked } from "./policy";

const decided = (decision: PolicyDecision["decision"]): PolicyDecision => ({
  decision, reasons: [], policy_version: "v1", phase: "plan", decided_at: "2026-12-07T10:00:00Z",
});

describe("policyBlocked", () => {
  it("flags denials, an unavailable engine and tampered plans", () => {
    for (const decision of ["denied", "unavailable", "tampered"] as const) {
      expect(policyBlocked({ policy_decision: decided(decision) })).toBe(true);
    }
  });

  it("leaves allowed and never-judged deployments alone", () => {
    expect(policyBlocked({ policy_decision: decided("allowed") })).toBe(false);
    expect(policyBlocked({ policy_decision: null })).toBe(false);
    expect(policyBlocked({})).toBe(false);
  });
});
