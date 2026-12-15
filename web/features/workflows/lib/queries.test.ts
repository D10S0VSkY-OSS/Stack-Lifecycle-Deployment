import { afterEach, describe, expect, it, vi } from "vitest";
import { toBody, toRun, workflowsApi } from "./queries";

const answer = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));
const RUN = {
  id: "4", workflow_id: "2", status: "RUNNING", project: "platform", action: "apply", nodes: [
    { key: "vpc", name: null, status: "PENDING", needs: [], requires_approval: true, approved: false,
      disabled: false, deploy_id: "9", task_id: null, error: null, outputs: null,
      spec: { kind: "stack" as const, stack_name: "aws-vpc", environment: "dev" } },
  ],
};

afterEach(() => vi.unstubAllGlobals());

describe("v2 workflows", () => {
  it("flattens a run's node spec and names the project the squad", () => {
    const run = toRun(RUN);
    expect([run.id, run.workflow_id, run.squad]).toEqual([4, 2, "platform"]);
    expect(run.nodes[0]).toMatchObject({ key: "vpc", deploy_id: 9, stack_name: "aws-vpc", kind: "stack" });
  });

  it("sends the squad field as the project", () => {
    expect(toBody({ name: "w", squad: "platform", description: "", definition: {} })).toEqual({
      name: "w", description: "", definition: {}, project: "platform",
    });
  });

  it("approves a gate on its v2 sub-resource", async () => {
    const fetcher = vi.fn(() => answer(RUN));
    vi.stubGlobal("fetch", fetcher);
    await workflowsApi("acme").approve(4, "vpc");
    expect(String((fetcher.mock.calls[0] as unknown as [string])[0])).toBe(
      "/api/api/v2/workspaces/acme/workflow-runs/4/nodes/vpc/approvals",
    );
  });
});

describe("a workflow's project", () => {
  it("is edited and sent back by slug when the slug differs from the legacy squad", async () => {
    const { toBody, toWorkflow } = await import("./queries");
    const row = { id: "1", name: "w", description: "", definition: { environments: {} }, project_id: "p-1", project: "legacy-squad" };
    const flow = toWorkflow(row as Parameters<typeof toWorkflow>[0], new Map([["p-1", "payments"]]));
    expect(flow.squad).toBe("payments");
    expect(toBody({ name: "w", squad: flow.squad, description: "", definition: { environments: {} } }).project).toBe("payments");
  });
});
