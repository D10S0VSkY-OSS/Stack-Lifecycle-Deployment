import { describe, expect, it } from "vitest";
import type { Account } from "@/features/cloud-accounts/lib/api";
import { accountOptions } from "./launch-scans-card";

const account = (provider: string, name: string, bindings: Account["bindings"]) =>
  ({ provider, name, bindings }) as unknown as Account;
const bound = (legacy_id: number, environment_id: string | null, project_id: string | null = "p1") => ({
  legacy_id,
  environment_id,
  project_id,
  all_projects: project_id === null,
});

describe("accountOptions", () => {
  it("groups every scannable provider and keeps unscannable ones out", () => {
    const groups = accountOptions(
      [
        account("gcp", "poc", [bound(1, "e1")]),
        account("aws", "prod", [bound(4, "e1"), bound(5, null, null)]),
        account("ssh", "vps", [bound(1, "e1")]),
        account("kubernetes", "lab", [bound(2, "e1")]),
      ],
      new Map([["p1", "data"]]),
      "no env",
    );
    expect(groups.map((g) => g.provider)).toEqual(["aws", "gcp", "kubernetes"]);
    expect(groups[0].options).toEqual([
      { value: "aws:4", label: "prod · data", ready: true, project: "data" },
      { value: "aws:5", label: "prod · * (no env)", ready: false, project: "" },
    ]);
  });
});
