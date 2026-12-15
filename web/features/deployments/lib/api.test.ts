import { afterEach, describe, expect, it, vi } from "vitest";
import { createBody, deployApi, updateBody } from "./api";
import { toDeployment, type DeploymentV2 } from "./v2";

afterEach(() => vi.unstubAllGlobals());

function api(answer: unknown = {}) {
  const calls: { url: string; method: string; key: string | null }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init: RequestInit = {}) => {
      calls.push({ url: url.replace(/^.*\/api\/v2/, ""), method: init.method ?? "GET", key: new Headers(init.headers).get("Idempotency-Key") });
      return Response.json(answer, { status: 200 });
    }),
  );
  return calls;
}

describe("deployment bodies for v2", () => {
  it("names the project by slug and the environment by id; plan mode is plan_only", () => {
    const body = createBody("plan", { name: "db", stack_name: "vpc", squad: "team", environment: "env-1", stack_branch: "", tags: [], variables: {} });
    expect(body).toMatchObject({ name: "db", stack: "vpc", project: "team", environment: "env-1", plan_only: true });
    expect(body.branch).toBeUndefined();
  });

  it("sends only DeploymentUpdate fields", () => {
    expect(Object.keys(updateBody({ stack_branch: "main", variables: {}, tags: [] }))).toEqual([
      "branch", "project_path", "tfvar_file", "tf_version", "tags", "variables", "webhook_url",
    ]);
  });
});

describe("deployApi", () => {
  it("deletes like v1: queues a destroy with a key, then forgets the record", async () => {
    const calls = api({ task_id: "t" });
    await deployApi("acme").remove("7");
    expect(calls.map((c) => [c.method, c.url])).toEqual([
      ["POST", "/workspaces/acme/deployments/7/destroys"],
      ["DELETE", "/workspaces/acme/deployments/7"],
    ]);
    expect(calls[0].key).toMatch(/^web-/);
  });

  it("locks, unlocks and drops a task on v2", async () => {
    const calls = api();
    const client = deployApi("acme");
    await client.lock("7");
    await client.unlock("7");
    await client.dropTask("t-1");
    expect(calls.map((c) => [c.method, c.url])).toEqual([
      ["PUT", "/workspaces/acme/deployments/7/lock"],
      ["DELETE", "/workspaces/acme/deployments/7/lock"],
      ["DELETE", "/workspaces/acme/tasks/t-1"],
    ]);
  });
});

describe("project of a deployment", () => {
  it("is the project's slug, not its legacy squad, when they differ", () => {
    const row = { id: "1", project_id: "p-1", project: "legacy-squad", environment_id: "e-1" } as DeploymentV2;
    const deploy = toDeployment(row, {}, new Map([["p-1", "payments"]]));
    expect(deploy.squad).toBe("payments");
    expect(createBody("apply", { squad: deploy.squad }).project).toBe("payments");
  });
});
