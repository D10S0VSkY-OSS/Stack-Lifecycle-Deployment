import { describe, expect, it } from "vitest";
import { stackBody, toStack, type StackV2 } from "./stacks-v2";

const ROW: StackV2 = {
  id: "3", name: "aws-s3-bucket", git_repo: "git://x/y.git", branch: "main", project_path: "s3",
  iac_type: "terraform", tf_version: "1.6.5", engine_options: {}, description: null,
  project_ids: ["p-1"], tags: null, icon_path: null,
  icon: null, requires_admin_approval: false,
  username: "admin", created_at: null, updated_at: null,
};

describe("v2 stacks", () => {
  it("shows projects by slug, and none as every project", () => {
    const slugs = new Map([["p-1", "platform"]]);
    expect(toStack(ROW, slugs)).toMatchObject({ id: 3, stack_name: "aws-s3-bucket", squad_access: ["platform"] });
    expect(toStack({ ...ROW, project_ids: [] }, slugs).squad_access).toEqual(["*"]);
  });

  it("names the stack on create only and sends every project as []", () => {
    const payload = { stack_name: "s3", squad_access: ["*"], git_repo: "g" };
    expect(stackBody(payload, false)).toEqual({ name: "s3", projects: [], git_repo: "g" });
    expect(stackBody({ ...payload, squad_access: ["platform"] }, true)).toEqual({ projects: ["platform"], git_repo: "g" });
  });
});
