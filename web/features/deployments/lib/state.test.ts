import { describe, expect, it } from "vitest";
import { generatedConfig, stateResources } from "./state";

describe("stateResources", () => {
  it("lists managed instances and skips data sources", () => {
    const state = {
      resources: [
        {
          mode: "managed",
          type: "aws_s3_bucket",
          name: "logs",
          provider: 'provider["registry.terraform.io/hashicorp/aws"]',
          instances: [{ attributes: { arn: "arn:aws:s3:::logs" } }],
        },
        { mode: "data", type: "aws_region", name: "current", instances: [{}] },
        { mode: "managed", type: "null_resource", name: "x", provider: "null", instances: [] },
      ],
    };
    expect(stateResources(state)).toEqual([
      {
        type: "aws_s3_bucket",
        name: "logs",
        address: "aws_s3_bucket.logs",
        id: "arn:aws:s3:::logs",
        provider: "aws",
      },
      { type: "null_resource", name: "x", address: "null_resource.x", id: "", provider: "null" },
    ]);
  });

  it("tolerates an empty or malformed state", () => {
    expect(stateResources(undefined)).toEqual([]);
    expect(stateResources({ resources: "nope" })).toEqual([]);
  });
});

describe("generatedConfig", () => {
  it("reads the generated HCL and reconcile summary", () => {
    const task = {
      result: {
        module: { generated_config: 'resource "x" "y" {}', reconcile: { reconciled: true, detail: "ok" } },
      },
    };
    expect(generatedConfig(task)).toEqual({
      generated_config: 'resource "x" "y" {}',
      reconciled: true,
      reconcile_detail: "ok",
    });
    expect(generatedConfig({}).generated_config).toBe("");
  });
});
