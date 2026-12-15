import { afterEach, describe, expect, it, vi } from "vitest";
import { getTask, listTasks, taskLogsUrl } from "./tasks-v2";

const answer = (body: unknown) => Promise.resolve(new Response(JSON.stringify(body), { status: 200 }));
const TASK = {
  id: "t-1", name: "net", action: "Apply", deployment_id: "7", project_id: "p",
  username: "alice", created_at: "2026-12-07T00:00:00",
};

afterEach(() => vi.unstubAllGlobals());

describe("v2 tasks", () => {
  it("lists rows the Tasks page reads", async () => {
    vi.stubGlobal("fetch", vi.fn(() => answer({ items: [TASK], next_cursor: null })));
    expect(await listTasks("acme")).toEqual([
      { deploy_id: 7, created_at: TASK.created_at, task_name: "net", task_id: "t-1", username: "alice", action: "Apply" },
    ]);
  });

  it("reads one task in the log views' {result} shape", async () => {
    const fetcher = vi.fn(() => answer({ ...TASK, state: "SUCCESS", output: { stdout: ["ok"] } }));
    vi.stubGlobal("fetch", fetcher);
    expect(await getTask("acme", "t-1")).toEqual({ result: { state: "SUCCESS", module: { stdout: ["ok"] } } });
    expect(String((fetcher.mock.calls[0] as unknown as [string])[0])).toBe("/api/api/v2/workspaces/acme/tasks/t-1");
  });

  it("streams the logs of the workspace's task and refuses a crafted id", () => {
    expect(taskLogsUrl("acme", "t-1")).toBe("/api/api/v2/workspaces/acme/tasks/t-1/logs");
    expect(() => taskLogsUrl("acme", "../x")).toThrow("Invalid path id");
  });
});
