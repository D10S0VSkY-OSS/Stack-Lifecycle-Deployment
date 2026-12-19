"use client";

import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { useTranslations } from "@/lib/i18n-client";
import type { NodeKind } from "../../types";
import { KIND_ICON, SOURCE_HANDLES } from "./kinds";
import styles from "./workflow-canvas.module.css";

export type StepNodeData = {
  label: string;
  kind: NodeKind;
  detail: string;
  status?: string;
};

export type StepFlowNode = Node<StepNodeData, "step">;

const HANDLE_TOP: Record<number, string[]> = { 1: ["50%"], 2: ["30%", "70%"] };

/** One workflow step on the canvas, with its live status in the run view. */
export function StepNode({ data, selected }: NodeProps<StepFlowNode>) {
  const t = useTranslations("workflows");
  const Icon = KIND_ICON[data.kind];
  const handles = SOURCE_HANDLES[data.kind];
  return (
    <div className={styles.node} data-kind={data.kind} data-selected={selected || undefined} data-status={data.status}>
      <Handle position={Position.Left} type="target" />
      <span className={styles.nodeIcon}>
        <Icon aria-hidden size={18} />
      </span>
      <span className={styles.nodeHead}>
        {/* In a run the status matters more; the icon already says the kind. */}
        {data.status ? <span className={styles.nodeStatus}>{t(`statuses.${data.status}`)}</span> : t(`kinds.${data.kind}`)}
      </span>
      <span className={styles.nodeLabel}>{data.label}</span>
      <span className={styles.nodeDetail}>{data.detail}</span>
      {handles.map((when, i) => (
        <Handle
          className={styles.handle}
          data-when={when}
          id={when}
          key={when}
          position={Position.Right}
          style={{ top: HANDLE_TOP[handles.length]?.[i] }}
          title={t(`edge.${when}`)}
          type="source"
        />
      ))}
    </div>
  );
}
