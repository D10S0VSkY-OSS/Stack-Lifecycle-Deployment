import { MarkerType, type Edge } from "@xyflow/react";
import { graphEdges, layoutPositions, NODE_HEIGHT, NODE_WIDTH } from "../../lib/layout";
import type { NodeKind, NodeWhen } from "../../types";
import { handleFor } from "./kinds";
import type { StepFlowNode } from "./step-node";

export interface FlowStep {
  key: string;
  needs: string[];
  when?: NodeWhen | null;
  kind: NodeKind;
  label: string;
  detail: string;
  status?: string;
  position?: { x: number; y: number } | null;
}

const EDGE_COLOR: Record<NodeWhen, string> = {
  success: "var(--muted-foreground)",
  always: "var(--muted-foreground)",
  failure: "var(--destructive)",
  true: "var(--success)",
  false: "var(--warning)",
};

/** React Flow nodes and edges for a list of steps (editor or run). */
export function toFlow(
  steps: FlowStep[],
  edgeLabel: (when: NodeWhen) => string,
  selected?: string | null,
): { nodes: StepFlowNode[]; edges: Edge[] } {
  const positions = layoutPositions(steps);
  const nodes: StepFlowNode[] = steps.map((s) => ({
    id: s.key,
    type: "step",
    // Known before they are drawn, so fitting the view counts their whole width.
    initialWidth: NODE_WIDTH,
    initialHeight: NODE_HEIGHT,
    position: positions.get(s.key) ?? { x: 0, y: 0 },
    selected: s.key === selected,
    data: { label: s.label, kind: s.kind, detail: s.detail, status: s.status },
  }));
  const edges: Edge[] = graphEdges(steps).map((e) => ({
    id: e.id,
    source: e.source,
    target: e.target,
    sourceHandle: handleFor(steps.find((s) => s.key === e.source)?.kind ?? "stack", e.when),
    label: e.when === "success" ? undefined : edgeLabel(e.when),
    style: { stroke: EDGE_COLOR[e.when], strokeDasharray: e.when === "always" ? "4 4" : undefined },
    markerEnd: { type: MarkerType.ArrowClosed, color: EDGE_COLOR[e.when] },
  }));
  return { nodes, edges };
}
