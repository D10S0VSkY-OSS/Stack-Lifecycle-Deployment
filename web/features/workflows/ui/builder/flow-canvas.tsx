"use client";

import "@xyflow/react/dist/style.css";
import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
} from "@xyflow/react";
import { useEffect, useMemo } from "react";
import { translate } from "@/lib/i18n";
import { useLocale, useTranslations } from "@/lib/i18n-client";
import type { NodeWhen } from "../../types";
import { StepNode, type StepFlowNode } from "./step-node";
import { toFlow, type FlowStep } from "./to-flow";
import styles from "./workflow-canvas.module.css";

const NODE_TYPES = { step: StepNode };

export interface CanvasEdits {
  onConnect: (from: string, to: string, when: NodeWhen) => void;
  onDisconnect: (from: string, to: string) => void;
  onRemove: (key: string) => void;
  onMove: (key: string, position: { x: number; y: number }) => void;
}

type Props = {
  items: FlowStep[];
  selected: string | null;
  onSelect: (key: string | null) => void;
  /** Without edits the canvas is read-only (the run view). */
  edits?: CanvasEdits;
};

/** The workflow as a graph: drag to place, drag from a handle to connect,
 * Delete/Backspace removes the selected step or edge. */
export function FlowCanvas({ items, selected, onSelect, edits }: Props) {
  const t = useTranslations("workflows");
  const locale = useLocale();
  // Not `t`: it is a new function each render and would loop the sync effects.
  const flow = useMemo(() => {
    const edgeLabel = (w: NodeWhen) => translate(`workflows.edge.${w}`, undefined, locale);
    return toFlow(items, edgeLabel, selected);
  }, [items, selected, locale]);
  const [nodes, setNodes, onNodesChange] = useNodesState<StepFlowNode>(flow.nodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>(flow.edges);
  useEffect(() => setNodes(flow.nodes), [flow.nodes, setNodes]);
  useEffect(() => setEdges(flow.edges), [flow.edges, setEdges]);
  const connect = (c: Connection) =>
    edits?.onConnect(c.source, c.target, (c.sourceHandle ?? "success") as NodeWhen);
  return (
    <div aria-label={t("canvasLabel")} className={styles.canvas} role="region">
      <ReactFlow<StepFlowNode, Edge>
        deleteKeyCode={edits ? ["Delete", "Backspace"] : null}
        edges={edges}
        fitView
        nodeTypes={NODE_TYPES}
        nodes={nodes}
        nodesConnectable={Boolean(edits)}
        nodesDraggable={Boolean(edits)}
        onConnect={edits ? connect : undefined}
        onEdgesChange={onEdgesChange}
        onEdgesDelete={(gone) => gone.forEach((e) => edits?.onDisconnect(e.source, e.target))}
        onNodeClick={(_, node) => onSelect(node.id)}
        onNodeDragStop={(_, node) => edits?.onMove(node.id, node.position)}
        onNodesChange={onNodesChange}
        onNodesDelete={(gone) => gone.forEach((n) => edits?.onRemove(n.id))}
        onPaneClick={() => onSelect(null)}
      >
        <Background />
        <Controls />
        <MiniMap pannable zoomable />
      </ReactFlow>
    </div>
  );
}
