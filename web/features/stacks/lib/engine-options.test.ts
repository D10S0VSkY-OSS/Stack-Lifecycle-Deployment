import { describe, expect, it } from "vitest";
import { parseEngineOptions } from "./engine-options";

describe("parseEngineOptions", () => {
  it("accepts only exact provider pins for terraform and tofu", () => {
    expect(parseEngineOptions("terraform", "{}").ok).toBe(true);
    expect(parseEngineOptions("tofu", "").ok).toBe(true);
    expect(parseEngineOptions("terraform", '{"tf_args": []}').ok).toBe(false);
    const pin = (version: string) => `{"provider_versions": {"hashicorp/aws": "${version}"}}`;
    expect(parseEngineOptions("terraform", pin("4.67.0")).ok).toBe(true);
    expect(parseEngineOptions("tofu", pin("4.67.0")).ok).toBe(true);
    expect(parseEngineOptions("terraform", pin("~> 6.0")).ok).toBe(false);
    expect(parseEngineOptions("terraform", '{"provider_versions": {"aws": "1.0.0"}}').ok).toBe(false);
  });

  it("checks terragrunt options", () => {
    expect(parseEngineOptions("terragrunt", '{"tf_binary":"tofu","flags":{"all":true}}').ok).toBe(true);
    expect(parseEngineOptions("terragrunt", '{"tf_binary":"bash"}').ok).toBe(false);
  });

  it("requires a persistent pulumi backend", () => {
    expect(parseEngineOptions("pulumi", "{}").ok).toBe(false);
    expect(parseEngineOptions("pulumi", '{"backend_url":"file:///tmp"}').ok).toBe(false);
    expect(parseEngineOptions("pulumi", '{"backend_url":"s3://state"}')).toEqual({
      ok: true,
      value: { backend_url: "s3://state" },
    });
  });

  it("keeps the cloudformation template inside the stack", () => {
    expect(parseEngineOptions("cloudformation", '{"template_file":"cfn/main.yaml"}').ok).toBe(true);
    expect(parseEngineOptions("cloudformation", '{"template_file":"../x.yaml"}').ok).toBe(false);
    expect(parseEngineOptions("cloudformation", '{"template_file":"/etc/x"}').ok).toBe(false);
  });

  it("rejects unknown cdk keys, bad JSON and unknown engines", () => {
    expect(parseEngineOptions("cdk", '{"stacks":["A"],"exclusively":true}').ok).toBe(true);
    expect(parseEngineOptions("cdk", '{"app":"x"}').ok).toBe(false);
    expect(parseEngineOptions("cdk", "{oops")).toEqual({ ok: false, error: "invalid JSON" });
    expect(parseEngineOptions("chef", "{}").ok).toBe(false);
    expect(parseEngineOptions("ansible", JSON.stringify({ playbook: "../x.yml" })).ok).toBe(false);
    expect(parseEngineOptions("ansible", JSON.stringify({ playbook: "web.yml", tags: ["nginx"] })).ok).toBe(true);
  });
});
