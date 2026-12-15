import { describe, expect, it, vi } from "vitest";
import type { Deployment, Stack } from "@/lib/sld";
import { findModelContext, registerSldTools, type WebTool } from "./bridge";
import type { BridgeDeps } from "./tools";

const DEPLOY = { id: 7, name: "web-prod", stack_name: "web", environment: "prod", squad: "core" };

function deps(confirmed = true): BridgeDeps {
  return {
    listDeployments: vi.fn(async () => [DEPLOY as Deployment]),
    listStacks: vi.fn(async () => [{ id: 1, stack_name: "web", iac_type: "terraform" } as Stack]),
    openDeployment: vi.fn(),
    showLogs: vi.fn(),
    uiAction: vi.fn(() => true),
    confirmRun: vi.fn(async () => confirmed),
    run: vi.fn(async () => ({ task: "t1" })),
  };
}

function fakeContext() {
  const tools = new Map<string, WebTool>();
  return {
    tools,
    registerTool: vi.fn((tool: WebTool) => void tools.set(tool.name, tool)),
    unregisterTool: vi.fn((name: string) => void tools.delete(name)),
  };
}

const call = (context: ReturnType<typeof fakeContext>, name: string, input = {}) =>
  context.tools
    .get(name)!
    .execute(input)
    .then((r) => JSON.parse(r.content[0]!.text));

describe("WebMCP bridge without the API", () => {
  it("finds nothing and registers nothing, without throwing", () => {
    expect(findModelContext({ document: {}, navigator: {} })).toBeNull();
    expect(findModelContext({ document: { modelContext: {} } })).toBeNull();
    expect(() => registerSldTools(deps(), null)()).not.toThrow();
  });
});

describe("WebMCP bridge with the API", () => {
  it("registers the SLD page tools and unregisters them all on cleanup", () => {
    const context = fakeContext();
    const cleanup = registerSldTools(deps(), context);
    expect([...context.tools.keys()]).toEqual([
      "sld_list_deployments",
      "sld_list_stacks",
      "sld_open_deployment",
      "sld_show_logs",
      "sld_run_deployment",
      "sld_navigate",
      "sld_filter_deployments",
      "sld_open_panel",
      "sld_toggle_theme",
      "sld_highlight",
    ]);
    cleanup();
    expect(context.tools.size).toBe(0);
  });

  it("lists and filters deployments and stacks", async () => {
    const context = fakeContext();
    registerSldTools(deps(), context);
    expect(await call(context, "sld_list_deployments", { query: "PROD" })).toHaveLength(1);
    expect(await call(context, "sld_list_deployments", { query: "nope" })).toHaveLength(0);
    expect(await call(context, "sld_list_stacks", { query: "terra" })).toHaveLength(1);
  });

  it("runs plan or apply only after the person confirms", async () => {
    const context = fakeContext();
    const bridge = deps(true);
    registerSldTools(bridge, context);
    expect(await call(context, "sld_run_deployment", { id: 7, kind: "apply" })).toMatchObject({
      ok: true,
    });
    expect(bridge.confirmRun).toHaveBeenCalledWith("apply", DEPLOY);
    expect(bridge.run).toHaveBeenCalledWith("apply", 7);
  });

  it("never runs when declined, unknown or asked to destroy", async () => {
    const context = fakeContext();
    const bridge = deps(false);
    registerSldTools(bridge, context);
    await call(context, "sld_run_deployment", { id: 7, kind: "plan" });
    await call(context, "sld_run_deployment", { id: 7, kind: "destroy" });
    await call(context, "sld_run_deployment", { id: 99, kind: "plan" });
    expect(bridge.run).not.toHaveBeenCalled();
  });

  it("hands UI actions to the shared dispatch table and opens logs", async () => {
    const context = fakeContext();
    const bridge = deps();
    registerSldTools(bridge, context);
    await call(context, "sld_navigate", { path: "/stacks" });
    await call(context, "sld_filter_deployments", { status: "failed", environment: "prod" });
    expect(await call(context, "sld_filter_deployments", { status: "exploded" })).toEqual({
      ok: false,
      error: "refused",
    });
    await call(context, "sld_open_panel", { id: 7, panel: "outputs" });
    await call(context, "sld_show_logs", { id: 7 });
    expect(vi.mocked(bridge.uiAction).mock.calls.map(([action]) => action)).toEqual([
      { action: "navigate", path: "/stacks" },
      { action: "navigate", path: "/deploys?status=failed&env=prod" },
      { action: "navigate", path: "/deploys/7?panel=outputs" },
    ]);
    expect(bridge.showLogs).toHaveBeenCalledWith(DEPLOY);
  });

  it("survives a browser that throws while registering", () => {
    const context = {
      registerTool: vi.fn(() => {
        throw new Error("denied");
      }),
    };
    expect(() => registerSldTools(deps(), context)()).not.toThrow();
  });
});
