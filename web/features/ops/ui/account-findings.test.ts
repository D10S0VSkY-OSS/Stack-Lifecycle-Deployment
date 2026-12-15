import { describe, expect, it } from "vitest";
import { latestPerAccount } from "./account-findings";
import type { ScanResult } from "@/features/records/types";

const scan = (id: number, over: Partial<ScanResult> = {}): ScanResult => ({
  id, provider: "aws", account_id: 1, scanner: "prowler", target: "a", squad: "p", environment: "e",
  status: "SUCCESS", fail_count: 1, pass_count: 1, summary: null, username: null, ...over,
});

describe("latestPerAccount", () => {
  it("keeps each account's newest finished cloud scan only", () => {
    const rows = [
      scan(5, { status: "FAILED" }),
      scan(4),
      scan(3),
      scan(2, { account_id: 2, scanner: "checkov" }),
      scan(1, { provider: "kubernetes", account_id: 2, scanner: "polaris" }),
    ];
    expect(latestPerAccount(rows).map((s) => s.id)).toEqual([4]);
  });
});
