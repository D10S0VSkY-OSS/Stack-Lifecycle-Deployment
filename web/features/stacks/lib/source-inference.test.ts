import { describe, expect, it } from "vitest";
import { applySourceStack, commonBackendUrl, knownRef, readableRepo } from "./source-inference";
import { EMPTY_FORM } from "./stack-payload";
import type { SourceStack } from "./stacks-v2";
import type { StackRecord } from "../types";

const SQS: SourceStack = {
  path: "pulumi-sqs",
  iac_type: "pulumi",
  version: "",
  tf_version: "",
  clouds: ["aws"],
  pulumi_stacks: ["dev"],
  runtime: "yaml",
  suggested_name: "aws_pulumi_sqs",
};
const ctx = { creating: true, backendUrl: "s3://state" };

describe("applySourceStack", () => {
  it("sets path, engine, Pulumi options and, on create, the name", () => {
    const form = applySourceStack(EMPTY_FORM, SQS, ctx, []);
    expect(form).toMatchObject({ project_path: "pulumi-sqs", iac_type: "pulumi", stack_name: "aws_pulumi_sqs" });
    expect(JSON.parse(form.engine_options)).toEqual({ backend_url: "s3://state", stack: "dev" });
  });

  it("keeps a name the user typed and options set for the same engine", () => {
    const mine = { ...EMPTY_FORM, stack_name: "aws_mine", iac_type: "pulumi", engine_options: '{"backend_url":"s3://mine"}' };
    const form = applySourceStack(mine, SQS, ctx, ["aws_other"]);
    expect(form.stack_name).toBe("aws_mine");
    expect(JSON.parse(form.engine_options)).toEqual({ backend_url: "s3://mine", stack: "dev" });
  });

  it("never renames on edit", () => {
    const form = applySourceStack({ ...EMPTY_FORM, stack_name: "aws-pulumi-sqs" }, SQS, { ...ctx, creating: false }, []);
    expect(form.stack_name).toBe("aws-pulumi-sqs");
  });

  it("puts only an exact terragrunt terraform pin in the options", () => {
    const tg = { ...SQS, iac_type: "terragrunt", pulumi_stacks: [] };
    expect(JSON.parse(applySourceStack(EMPTY_FORM, { ...tg, tf_version: "1.9.8" }, ctx, []).engine_options)).toEqual({
      tf_version: "1.9.8",
    });
    expect(JSON.parse(applySourceStack(EMPTY_FORM, { ...tg, tf_version: "~> 1.6" }, ctx, []).engine_options)).toEqual({});
  });
});

describe("repository checks", () => {
  it("reads only https and git:// URLs", () => {
    expect(readableRepo("git://git-examples/sld-examples.git")).toBe(true);
    expect(readableRepo("https://github.com/a/b.git")).toBe(true);
    expect(readableRepo("git@github.com:a/b.git")).toBe(false);
    expect(readableRepo("https://gith")).toBe(true);
    expect(readableRepo("ssh://x/y")).toBe(false);
  });

  it("asks for folders only at an advertised ref", () => {
    const refs = { default: "main", branches: ["main"], tags: ["v1"] };
    expect([knownRef(refs, "v1"), knownRef(refs, "ma"), knownRef(undefined, "main")]).toEqual([true, false, false]);
  });

  it("proposes the backend most Pulumi stacks use", () => {
    const stack = (url: string, iac = "pulumi") => ({ iac_type: iac, engine_options: { backend_url: url } }) as unknown as StackRecord;
    expect(commonBackendUrl([stack("s3://a"), stack("s3://b"), stack("s3://b"), stack("s3://c", "terraform")])).toBe("s3://b");
    expect(commonBackendUrl(undefined)).toBe("");
  });
});
