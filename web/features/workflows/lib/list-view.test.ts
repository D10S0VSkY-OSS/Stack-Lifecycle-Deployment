import { describe, expect, it } from "vitest";
import type { WorkflowDef } from "../types";
import {
  filterWorkflows,
  lastRuns,
  listState,
  nodeCount,
  previewColumns,
  recentRuns,
  workflowProjects,
  type ListedRun,
} from "./list-view";
import { TEMPLATES } from "./templates";

const flow = (
  id: number,
  name: string,
  squad: string,
  description: string | null = null,
): WorkflowDef => ({
  id,
  name,
  squad,
  description,
  definition: { environments: { a: {}, b: {} } },
});

const run = (id: number, workflow_id: number, created_at: string | null): ListedRun => ({
  id,
  workflow_id,
  created_at,
  status: "COMPLETED",
  squad: "platform",
  action: "apply",
  nodes: [],
});

const flows = [
  flow(1, "Promote API", "platform", "dev to pro"),
  flow(2, "Blue green", "web"),
  flow(3, "Nightly", "platform", "rebuilds the API cache"),
];

describe("filterWorkflows", () => {
  it("matches name or description, case-insensitive", () => {
    expect(filterWorkflows(flows, { query: " api ", project: "" }).map((w) => w.id)).toEqual([
      1, 3,
    ]);
  });

  it("narrows to one project", () => {
    expect(filterWorkflows(flows, { query: "", project: "web" }).map((w) => w.id)).toEqual([2]);
  });

  it("combines query and project", () => {
    expect(filterWorkflows(flows, { query: "blue", project: "platform" })).toEqual([]);
  });
});

describe("listState", () => {
  it("is empty when there are no workflows at all", () => expect(listState(0, 0)).toBe("empty"));
  it("tells a filter with no hits from an empty list", () =>
    expect(listState(3, 0)).toBe("noMatches"));
  it("shows items otherwise", () => expect(listState(3, 1)).toBe("items"));
});

describe("runs", () => {
  const runs = [
    run(1, 1, "2026-12-01T10:00:00Z"),
    run(2, 1, "2026-12-03T10:00:00Z"),
    run(3, 2, null),
    run(4, 2, "2026-12-02T10:00:00Z"),
  ];

  it("orders recent runs newest first and caps them", () => {
    expect(recentRuns(runs, 3).map((r) => r.id)).toEqual([2, 4, 1]);
  });

  it("keeps the newest run of each workflow", () => {
    const last = lastRuns(runs);
    expect(last.get(1)?.id).toBe(2);
    expect(last.get(2)?.id).toBe(4);
    expect(last.has(3)).toBe(false);
  });
});

describe("workflow facts", () => {
  it("lists each project once, sorted", () =>
    expect(workflowProjects(flows)).toEqual(["platform", "web"]));
  it("counts nodes", () => expect(nodeCount(flows[0]!)).toBe(2));
});

describe("previewColumns", () => {
  it("lays the promote template out as dev → pre → approval → pro", () => {
    const columns = previewColumns(TEMPLATES.promote(["net"]));
    expect(columns.map((c) => c.map((s) => s.environment ?? s.kind))).toEqual([
      ["dev"],
      ["pre"],
      ["approval"],
      ["pro"],
    ]);
  });

  it("stacks parallel steps in one column", () => {
    const columns = previewColumns(TEMPLATES.localstack(["s3-bucket"]));
    expect(columns[1]?.map((s) => s.key)).toEqual(["queue", "table"]);
  });
});
