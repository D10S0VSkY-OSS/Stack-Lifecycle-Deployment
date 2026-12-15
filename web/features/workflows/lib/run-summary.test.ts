import { describe, expect, it } from "vitest";
import { runTotals } from "./run-summary";

describe("runTotals", () => {
  it("sums cost and the latest IaC scan per stack of the run", () => {
    const deploys = [
      { id: 1, name: "a", stack_name: "aws_a", environment: "dev", cost: { monthly: 1.005, currency: "EUR" } },
      { id: 2, name: "b", stack_name: "aws_b", environment: "dev", cost: null },
    ];
    const scans = [
      { id: 1, scanner: "checkov", target: "aws_a", fail_count: 9 },
      { id: 3, scanner: "checkov", target: "aws_a", fail_count: 2 },
      { id: 4, scanner: "prowler", target: "aws_b", fail_count: 50 },
      { id: 5, scanner: "trivy", target: "other", fail_count: 7 },
    ];
    expect(runTotals(deploys, scans)).toEqual({ cost: 1, currency: "EUR", issues: 2 });
  });
});
