import { describe, expect, it } from "vitest";
import type { StackRecord } from "../types";
import { formFromStack, toPayload } from "./stack-payload";

const stack: StackRecord = {
  id: 1,
  stack_name: "aws_vpc",
  git_repo: "https://github.com/org/vpc.git",
  branch: "main",
  description: "VPC",
  iac_type: "pulumi",
  tf_version: "3.100.0",
  project_path: "infra",
  squad_access: ["squad1", "squad2"],
  engine_options: { backend_url: "s3://state" },
  tags: ["network"],
  icon_path: "aws.svg",
  icon: "network",
  requires_admin_approval: true,
};

describe("stack payload", () => {
  it("round-trips every field so an edit never wipes one", () => {
    const result = toPayload(formFromStack(stack));
    expect(result).toEqual({
      ok: true,
      payload: {
        stack_name: "aws_vpc",
        git_repo: "https://github.com/org/vpc.git",
        branch: "main",
        iac_type: "pulumi",
        tf_version: "3.100.0",
        project_path: "infra",
        squad_access: ["squad1", "squad2"],
        description: "VPC",
        tags: ["network"],
        engine_options: { backend_url: "s3://state" },
        icon_path: "aws.svg",
        icon: "network",
        requires_admin_approval: true,
      },
    });
  });

  it("defaults squads to * and reports the failing field", () => {
    const ok = toPayload({ ...formFromStack(stack), squad_access: " " });
    expect(ok.ok && ok.payload.squad_access).toEqual(["*"]);
    expect(toPayload({ ...formFromStack(stack), stack_name: "bad name" })).toMatchObject({
      ok: false,
      field: "stack_name",
    });
    expect(toPayload({ ...formFromStack(stack), engine_options: "{}" })).toMatchObject({
      ok: false,
      field: "engine_options",
    });
  });
});
