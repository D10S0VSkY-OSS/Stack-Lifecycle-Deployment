import { describe, expect, it } from "vitest";
import type { Account } from "@/features/cloud-accounts/lib/api";
import type { WorkflowDef } from "@/features/workflows/types";
import type { Deployment, Stack } from "@/lib/sld";
import { matchesWords, searchResults, type SearchSources } from "./search-results";

const sources: SearchSources = {
  sections: [
    { title: "Proveedores", meta: "Cloud", href: "/providers" },
    { title: "Stacks", meta: "Workspace", href: "/stacks" },
  ],
  deployments: [
    { id: 1, name: "tg-logs", stack_name: "aws-tg-s3", environment: "dev", squad: "core" },
    { id: 2, name: "jobs", stack_name: "aws-pulumi-sqs", environment: "prod", squad: "core" },
  ] as Deployment[],
  stacks: [{ id: 7, stack_name: "aws-tg-s3", iac_type: "terragrunt", description: "" }] as Stack[],
  providers: [{ id: "a1", name: "prod-account", provider: "aws", region: "eu-west-1" }] as Account[],
  workflows: [{ id: 3, name: "release train", squad: "core", description: null }] as WorkflowDef[],
};

describe("searchResults", () => {
  it("matches every word in any case, across deployments and stacks", () => {
    const found = searchResults(sources, "TG s3", "all");
    expect(found.map((r) => r.href)).toEqual(["/deploys/1", "/stacks/7"]);
  });

  it("narrows to one kind with a chip", () => {
    expect(searchResults(sources, "aws", "stack").map((r) => r.href)).toEqual(["/stacks/7"]);
    expect(searchResults(sources, "prod", "deployment").map((r) => r.href)).toEqual(["/deploys/2"]);
  });

  it("finds sections, providers and workflows, sections first", () => {
    expect(searchResults(sources, "", "all").map((r) => r.kind).slice(0, 2)).toEqual(["section", "section"]);
    expect(searchResults(sources, "proveedores", "all").map((r) => r.kind)).toEqual(["section"]);
    expect(searchResults(sources, "prod", "provider").map((r) => r.href)).toEqual(["/providers"]);
    expect(searchResults(sources, "release", "workflow").map((r) => r.href)).toEqual(["/workflows/3"]);
  });

  it("gives every result a distinct key", () => {
    const keys = searchResults(sources, "", "all").map((r) => r.key);
    expect(new Set(keys).size).toBe(keys.length);
  });
});

describe("matchesWords", () => {
  it("needs every word, ignoring case and extra spaces", () => {
    expect(matchesWords("Alice admin@x.io", "  ALICE  x.io ")).toBe(true);
    expect(matchesWords("Alice", "alice bob")).toBe(false);
  });
});
