import { afterEach, describe, expect, it, vi } from "vitest";
import { getDeployment, listDeployments, toCsvRow, toDeployment, type DeploymentV2 } from "./v2";

const ROW: DeploymentV2 = {
  id: "7", name: "net", stack: "vpc", project_id: "p", environment_id: "e", project: "team",
  environment: "dev", action: "Apply", task_id: "t-1", branch: "main", tags: ["a"],
  tf_version: "1.6.5", project_path: "envs/dev", tfvar_file: "dev.tfvars", protected: true,
  requires_approval: false, approved: false, approved_by: null, drift: null, cost: null,
  policy_decision: null, username: "alice", created_at: "2026-12-07T00:00:00", updated_at: null,
};

const answer = (body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
const PROJECTS = { items: [{ id: "p", slug: "team" }], next_cursor: null };
const isProjects = (url: unknown) => String(url).includes("/projects");

afterEach(() => vi.unstubAllGlobals());

describe("v2 deployments", () => {
  it("maps v2 names onto the board's shape", () => {
    const d = toDeployment(ROW, { region: "••••" });
    expect([d.id, d.stack_name, d.stack_branch, d.squad]).toEqual([7, "vpc", "main", "team"]);
    expect([d.project_path, d.tfvar_file, d.variables]).toEqual(["envs/dev", "dev.tfvars", { region: "••••" }]);
  });

  it("exports the project column under its own name, in the same place", () => {
    const row = toCsvRow(toDeployment(ROW));
    const board = Object.keys(toDeployment(ROW));
    expect(Object.keys(row)).toEqual(board.map((k) => (k === "squad" ? "project" : k)));
    expect(row.project).toBe("team");
  });

  it("lists through the workspace's keyset pages", async () => {
    const pages = [{ items: [ROW], next_cursor: "c" }, { items: [{ ...ROW, id: "8" }], next_cursor: null }];
    const fetcher = vi.fn((url: string) => answer(isProjects(url) ? PROJECTS : pages.shift()));
    vi.stubGlobal("fetch", fetcher);
    expect((await listDeployments("acme")).map((d) => d.id)).toEqual([7, 8]);
    const urls = fetcher.mock.calls.map((c) => String(c[0]));
    expect(urls.some((u) => u.endsWith("/api/v2/workspaces/acme/deployments?limit=200&cursor=c"))).toBe(true);
  });

  it("reads one with its masked variables and refuses a crafted id", async () => {
    const fetcher = vi.fn((url: string) =>
      answer(isProjects(url) ? PROJECTS : url.endsWith("/variables") ? { variables: { k: "v" } } : ROW),
    );
    vi.stubGlobal("fetch", fetcher);
    expect((await getDeployment("acme", "7")).variables).toEqual({ k: "v" });
    await expect(getDeployment("acme", "../users")).rejects.toThrow("Invalid path id");
  });
});
