import {
  Bell,
  Clock,
  GitBranch,
  GitMerge,
  Layers,
  Play,
  ShieldCheck,
  Undo2,
  type LucideIcon,
} from "lucide-react";
import type { NodeKind, NodeWhen } from "../../types";

export const KIND_ICON: Record<NodeKind, LucideIcon> = {
  stack: Layers,
  rollback: Undo2,
  approval: ShieldCheck,
  condition: GitBranch,
  join: GitMerge,
  trigger: Play,
  delay: Clock,
  notify: Bell,
};

export const KIND_ORDER: NodeKind[] = [
  "stack",
  "approval",
  "condition",
  "join",
  "rollback",
  "delay",
  "notify",
  "trigger",
];

/** Outgoing handles per kind: the handle a connection starts from sets the
 * target's `when` (condition → true/false, deploys → success/failure). */
export const SOURCE_HANDLES: Record<NodeKind, NodeWhen[]> = {
  stack: ["success", "failure"],
  rollback: ["success", "failure"],
  approval: ["success", "failure"],
  condition: ["true", "false"],
  join: ["success"],
  trigger: ["success"],
  delay: ["success"],
  notify: ["success"],
};

/** The handle an edge leaves from: the one named like its `when`, else the first. */
export const handleFor = (kind: NodeKind, when: NodeWhen): NodeWhen =>
  SOURCE_HANDLES[kind].includes(when) ? when : SOURCE_HANDLES[kind][0] ?? "success";
