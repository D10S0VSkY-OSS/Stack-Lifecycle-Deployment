"use client";

import { useMemo, useState } from "react";
import type { RunNode, WorkflowRun } from "../../types";
import { FlowCanvas } from "../builder/flow-canvas";
import type { FlowStep } from "../builder/to-flow";
import { RunNodePanel } from "./run-node-panel";

const DETAIL = (n: RunNode) =>
  n.kind === "stack" || !n.kind ? [n.stack_name, n.environment].filter(Boolean).join(" · ") : (n.error ?? "");

export function runSteps(nodes: RunNode[]): FlowStep[] {
  return nodes.map((n) => ({
    key: n.key,
    needs: n.needs,
    when: n.when,
    kind: n.kind ?? "stack",
    label: n.name ?? n.key,
    detail: DETAIL(n),
    status: n.status,
    position: n.position,
  }));
}

/** The whole run as its DAG, live status per step; click a step for its
 * actions (approve, reject, retry, logs) in the side panel. */
export function RunGraph({ run }: { run: WorkflowRun }) {
  const [selected, setSelected] = useState<string | null>(
    () => run.nodes.find((n) => n.status === "PENDING_APPROVAL")?.key ?? null,
  );
  const items = useMemo(() => runSteps(run.nodes), [run.nodes]);
  const node = run.nodes.find((n) => n.key === selected) ?? null;
  return (
    <div className={node ? "grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]" : "grid gap-4"}>
      <div className="min-w-0">
        <FlowCanvas items={items} onSelect={setSelected} selected={selected} />
      </div>
      <RunNodePanel node={node} runId={run.id} />
    </div>
  );
}
