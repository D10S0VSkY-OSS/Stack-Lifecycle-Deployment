import { describe, expect, it } from "vitest";
import { registerPayload, rowsFromTree, shortRepo, suggestName } from "./git-import";
import { importPayload, type ImportInfraForm } from "./import-infra";

describe("git import", () => {
  it("shortens repo URLs to owner/repo", () => {
    expect(shortRepo("https://github.com/acme/infra.git")).toBe("acme/infra");
    expect(shortRepo("https://gitlab.example.com/g/sub/infra")).toBe("g/sub/infra");
    expect(shortRepo("git@github.com:acme/infra.git")).toBe("acme/infra");
    expect(shortRepo("http://git-http:8300/stacks.git")).toBe("stacks");
    expect(shortRepo("not a url")).toBe("not a url");
  });

  it("suggests API-safe names and keeps known engines", () => {
    expect(suggestName("https://gitlab.com/g/infra.git", "envs/dev")).toBe("infra_envs_dev");
    const rows = rowsFromTree({
      repo_url: "https://gitlab.com/g/infra.git",
      branch: "main",
      has_token: false,
      stacks: [{ path: "", name: "(root)", iac_type: "weird" }],
    });
    expect(rows).toEqual([{ path: "", stack_name: "infra_root", iac_type: "terraform", selected: true }]);
    expect(registerPayload(rows[0]!, "https://gitlab.com/g/infra.git", "")).toMatchObject({
      branch: "main",
      squad_access: ["*"],
      project_path: "",
    });
  });
});

describe("import infra", () => {
  const form: ImportInfraForm = {
    name: "adopt-db",
    squad: "squad1",
    environment: "dev",
    branch: "main",
    project_path: "",
    tfvar_file: "",
    tf_version: "",
    variables: '{"region":"eu-west-1"}',
    blocks: [
      { address: "aws_s3_bucket.this", id: "my-bucket" },
      { address: "", id: "" },
    ],
  };

  it("keeps complete import blocks only", () => {
    const result = importPayload("aws_s3", form);
    expect(result.ok && result.payload.import_blocks).toEqual([
      { address: "aws_s3_bucket.this", id: "my-bucket" },
    ]);
  });

  it("needs one block and object variables", () => {
    expect(importPayload("aws_s3", { ...form, blocks: [] })).toEqual({ ok: false, field: "blocks" });
    expect(importPayload("aws_s3", { ...form, variables: "[1]" })).toEqual({ ok: false, field: "variables" });
  });

  it("builds the v2 body: project slug, environment id, no empty strings", () => {
    const result = importPayload("aws_s3", { ...form, squad: "payments", environment: "env-id" });
    expect(result).toEqual({
      ok: true,
      payload: {
        name: "adopt-db", stack: "aws_s3", project: "payments", environment: "env-id",
        branch: "main", variables: { region: "eu-west-1" },
        import_blocks: [{ address: "aws_s3_bucket.this", id: "my-bucket" }],
      },
    });
  });
});
