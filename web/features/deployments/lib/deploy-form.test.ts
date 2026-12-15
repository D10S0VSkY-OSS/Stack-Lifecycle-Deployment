import { describe, expect, it } from "vitest";
import {
  editDeploySchema,
  fieldErrors,
  newDeploySchema,
  toCreatePayload,
  toUpdatePayload,
} from "./deploy-form";

const base = {
  stack_name: "aws_vpc",
  name: "vpc-dev",
  squad: "squad1",
  environment: "develop",
  stack_branch: "main",
  project_path: "envs/dev",
  tfvar_file: "",
  tf_version: "",
  tags: "prod, db ,",
  variables: '{"cidr": "10.0.0.0/16"}',
};

describe("new deploy form", () => {
  it("builds the create payload", () => {
    const payload = toCreatePayload(newDeploySchema.parse(base));
    expect(payload).toMatchObject({
      name: "vpc-dev",
      tags: ["prod", "db"],
      variables: { cidr: "10.0.0.0/16" },
      tf_version: undefined,
    });
  });

  it("rejects names the API rejects and non-object variables", () => {
    const result = newDeploySchema.safeParse({ ...base, name: "vpc dev", variables: "[1]" });
    expect(result.success).toBe(false);
    if (!result.success) {
      expect(fieldErrors(result.error)).toEqual({ name: "invalidName", variables: "invalidVariables" });
    }
  });

  it("rejects tags with forbidden characters", () => {
    expect(newDeploySchema.safeParse({ ...base, tags: "ok, bad;tag" }).success).toBe(false);
  });
});

describe("edit deploy form", () => {
  const edit = { ...base, webhook_url: "" };

  it("drops a blank webhook and keeps an explicit version", () => {
    const payload = toUpdatePayload(editDeploySchema.parse({ ...edit, tf_version: "1.7.0" }));
    expect(payload.webhook_url).toBeUndefined();
    expect(payload.tf_version).toBe("1.7.0");
  });

  it("validates the webhook url", () => {
    expect(editDeploySchema.safeParse({ ...edit, webhook_url: "nope" }).success).toBe(false);
  });
});
