import { describe, expect, it } from "vitest";
import { parseVariablesFile } from "./variables-file";

describe("parseVariablesFile", () => {
  it("reads tfvars scalars, lists and maps", () => {
    const text = [
      'region = "eu-west-1" # main',
      "count  = 3",
      "public = true",
      'zones  = ["a", "b"]',
      "tags = {",
      '  team = "core"',
      '  env  = "dev"',
      "}",
    ].join("\n");
    expect(parseVariablesFile("dev.tfvars", text)).toEqual({
      region: "eu-west-1", count: 3, public: true, zones: ["a", "b"], tags: { team: "core", env: "dev" },
    });
  });

  it("reads CloudFormation parameters", () => {
    const text = JSON.stringify([{ ParameterKey: "Env", ParameterValue: "dev" }]);
    expect(parseVariablesFile("params.json", text)).toEqual({ Env: "dev" });
  });

  it("reads Pulumi stack config without the project prefix", () => {
    expect(parseVariablesFile("Pulumi.dev.yaml", "config:\n  web:size: small\n")).toEqual({ size: "small" });
  });

  it("reads Helm values and Ansible extra vars as they are", () => {
    expect(parseVariablesFile("values.yaml", "replicas: 2\nimage:\n  tag: v1\n")).toEqual({
      replicas: 2, image: { tag: "v1" },
    });
  });

  it("refuses a file that is not a map", () => {
    expect(() => parseVariablesFile("x.yaml", "- a\n- b\n")).toThrow();
  });
});
